"""Dispatch Resolve editorial workloads through Codex MCP and monitor local renders."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

from ambiente import executable
from editor import command, probe, validate
from etapa_ia import usage_from_events, Pending, read_json
from fonte import save_json
from montagem_canal import parse, score


ROOT=Path(__file__).resolve().parents[1]
INSTALL=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Blackmagic Design/DaVinci Resolve'
MODULES=Path(os.environ.get('ProgramData',r'C:\ProgramData'))/'Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting/Modules'


def connect():
    if str(MODULES) not in sys.path: sys.path.insert(0,str(MODULES))
    os.environ.setdefault('RESOLVE_SCRIPT_LIB',str(INSTALL/'fusionscript.dll'))
    try:
        import DaVinciResolveScript as dvr
        resolve=dvr.scriptapp('Resolve')
    except (ImportError,OSError) as exc:
        raise Pending('API local do DaVinci Resolve indisponível.') from exc
    if not resolve: raise Pending('A API local do DaVinci Resolve Studio ainda não está acessível.')
    return resolve


def resolve_running():
    """Detect an existing Resolve process so startup does not open duplicates."""
    result=subprocess.run(['tasklist','/FI','IMAGENAME eq Resolve.exe','/FO','CSV','/NH'],
                          capture_output=True,text=True,errors='replace',timeout=10,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    if result.returncode: raise Pending('Não foi possível consultar os processos locais do Resolve.')
    return '"resolve.exe"' in result.stdout.lower()


def launch_local():
    program=INSTALL/'Resolve.exe'
    if not program.is_file(): raise Pending('DaVinci Resolve Studio não encontrado na instalação local.')
    env=os.environ.copy()
    for key in ('PYTHONPATH','PYTHONHOME','PYTHONIOENCODING'):
        env.pop(key,None)
    flags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0
    subprocess.Popen([str(program),'-nogui'],cwd=INSTALL,env=env,stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)


def ensure_ready(directory,cfg):
    """Wait locally for Resolve to finish startup before invoking the MCP."""
    timeout=cfg.get('resolve_startup_timeout_seconds',300)
    begin=time.monotonic(); launches=0
    progress=directory/'startup.local.json'
    while True:
        try:
            resolve=connect()
            if resolve.GetProjectManager() and resolve.GetVersionString():
                save_json(progress,{'status':'ready','elapsed_seconds':round(time.monotonic()-begin),'timeout_seconds':timeout})
                return
        except (Pending,RuntimeError):
            pass
        elapsed=time.monotonic()-begin
        if elapsed>=timeout:
            save_json(progress,{'status':'timeout','elapsed_seconds':round(elapsed),'timeout_seconds':timeout})
            raise Pending(f'DaVinci Resolve não disponibilizou a API local em {timeout}s. Abra o Resolve, aguarde a inicialização e retome.')
        if not resolve_running():
            if launches>=2:
                save_json(progress,{'status':'failed','elapsed_seconds':round(elapsed),'timeout_seconds':timeout})
                raise Pending('O processo do DaVinci Resolve encerrou durante a inicialização. Abra o Resolve e verifique a mensagem exibida antes de retomar.')
            launch_local(); launches+=1
        save_json(progress,{'status':'starting','elapsed_seconds':round(elapsed),'timeout_seconds':timeout})
        time.sleep(min(3,timeout-elapsed))


def letterbox_crop(source,video,duration):
    if video.get('sample_aspect_ratio','1:1')!='1:1':
        return None
    width,height=video['width'],video['height']
    rectangles=[]
    for fraction in (.15,.5,.85):
        result=subprocess.run([executable('ffmpeg'),'-hide_banner','-nostdin','-ss',str(duration*fraction),
                               '-i',str(source),'-an','-vf','cropdetect=limit=20:round=2:reset=0',
                               '-frames:v','50','-f','null','-'],capture_output=True,text=True,
                              encoding='utf8',errors='replace')
        matches=re.findall(r'crop=(\d+):(\d+):(\d+):(\d+)',result.stderr)
        if result.returncode or not matches:
            return None
        w,h,x,y=map(int,matches[-1])
        if w<=0 or h<=0 or x+w>width or y+h>height:
            return None
        rectangles.append((x,y,x+w,y+h))
    x=min(r[0] for r in rectangles); y=min(r[1] for r in rectangles)
    w=max(r[2] for r in rectangles)-x; h=max(r[3] for r in rectangles)-y
    if (w,h)!=(width,height) and abs(w/h-16/9)<.02:
        return f'crop={w}:{h}:{x}:{y}'
    return None


def resolve_source(folder,original=None):
    source=folder/'source.mp4'; video,audio,duration=probe(source)
    fps=Fraction(video['avg_frame_rate'])
    if not audio or video.get('color_transfer') in ('smpte2084','arib-std-b67'):
        raise Pending('A montagem Resolve exige fonte SDR com áudio.')
    if (fps in (Fraction(30),Fraction(30000,1001)) and Fraction(video['r_frame_rate'])==fps
            and video['width']*9==video['height']*16 and video.get('sample_aspect_ratio','1:1')=='1:1'):
        return source,video,duration
    # Keep transcription timestamps and the original intact while adapting
    # unsupported source geometry/frame rates for the Resolve project.
    with source.open('rb') as handle:
        digest=hashlib.file_digest(handle,'sha256').hexdigest()[:16]
    target=folder/f'source-resolve-v2-{digest}.mp4'
    if not target.exists() and original and (original/target.name).is_file():
        temporary=target.with_suffix('.working.mp4')
        shutil.copy2(original/target.name,temporary)
        temporary.replace(target)
    if not target.exists():
        width,height=(1920,1080) if video['height']>=1080 else (1280,720)
        temporary=target.with_suffix('.working.mp4')
        crop=letterbox_crop(source,video,duration)
        if crop:
            geometry=f'{crop},scale={width}:{height}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={width}:{height}'
        else:
            geometry=f'scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2'
        command('ffmpeg','-nostdin','-v','error','-y','-i',source,'-map','0:v:0','-map','0:a:0',
                '-vf',f'{geometry},setsar=1,fps=30',
                '-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',
                '-c:a','aac','-b:a','192k','-ar','48000','-ac','2',temporary)
        temporary.replace(target)
    video,_,duration=probe(target)
    return target,video,duration


def manifest(folder,name,output,receipt,project_name,original=None):
    source,video,duration=resolve_source(folder,original)
    fps=Fraction(video['avg_frame_rate'])
    width,height=(1920,1080) if video['height']>=1080 else (1280,720)
    cuts,titles,plates=parse(folder,duration,fps)
    media=folder/'render'; media.mkdir(exist_ok=True)
    native=[]; qa=[]; position=0
    for index,(start,end,title) in enumerate(cuts):
        first,last=round(start*fps),round(end*fps); count=last-first
        def frame(at): return min(count,max(0,round(at*fps)-first))
        cards=[{'start':frame(a),'end':frame(b),'label':label,'rows':[{'frame':frame(at),'text':text} for at,text in rows],
                'size':size,'style':style} for a,b,label,rows,size,style in titles[index]]
        images=[]
        for _,a,b,image in (p for p in plates if p[0]==index):
            path=folder/image
            stream=json.loads(command('ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',path))['streams'][0]
            at,stop=frame(a),frame(b)
            images.append({'start':at,'end':stop,'path':str(path.resolve()),'width':stream['width'],'height':stream['height'],
                           'cards':[c for c in cards if c['style']=='imagem' and at<=c['start'] and c['end']<=stop],
                           'reverse':(index+len(images)+1)%2==0})
        native.append({'title':title,'in_frame':first,'out_frame':last,'frames':count,'timeline_frame':position,
                       'cards':[c for c in cards if c['style']!='imagem'],'plates':images})
        qa.append({'title':title,'source_in':start,'source_out':end,'timeline_in':float(position/fps),'frames':count,'media':str(source.resolve())})
        position+=count
    length=float(position/fps)
    music=media/f'resolve-score-{position}-{fps.numerator}-{fps.denominator}.wav'
    if not music.exists():
        temp=music.with_suffix('.working.wav'); score(temp,length); temp.replace(music)
    rate='30' if fps==30 else '29.97'
    layout={'fps':str(fps),'width':width,'height':height,'duration':length,'cuts':qa,'illustrations':plates,'score':music.name,'backend':'resolve_mcp'}
    save_json(media/f'{name}.json',layout)
    return {'project':project_name,'timeline':name,'source':str(source.resolve()),'width':width,'height':height,'rate':rate,
            'cuts':native,'total_frames':position,'score':str(music.resolve()),'receipt':str(receipt.resolve()),
            'drt':str((media/f'{name}.drt').resolve()),'drp':str((media/f'{name}.drp').resolve()),
            'output_dir':str(output.parent.resolve()),'output_name':output.stem,'output':str(output.resolve())}


def dispatch(directory,manifest_path,cfg,action='execute'):
    """Codex invokes a scoped sequence of native timeline operations through MCP."""
    mcp=INSTALL/'ResolveMCP.exe'
    if not mcp.is_file(): raise Pending('Servidor MCP do DaVinci Resolve não encontrado.')
    ensure_ready(directory,cfg)
    attempt=1+len(list(directory.glob('resolve-*.events.jsonl')))
    events=directory/f'resolve-{attempt:02d}.events.jsonl'
    metrics=directory/f'resolve-{attempt:02d}.metrics.json'
    data=read_json(manifest_path)
    steps=[(action,'')]
    if action=='preview':
        steps=[('prepare',''),*[('edit_cut',f', {i}') for i in range(len(data['cuts']))],('render_preview','')]
    scripts=[f'import sys\nsys.path.insert(0,{str(ROOT/"scr")!r})\n'
             f'from resolve_native import {operation}\nresult={operation}(resolve,{str(manifest_path.resolve())!r}{extra})'
             for operation,extra in steps]
    prompt=('Use the local davinci_resolve MCP to carry out the approved editorial timeline operations below. '
            'Resolve is already running and its local scripting API has responded. '
            'Call run_script_unsafe separately with timeout 60 for each script, in order. Stop on an actual error. '
            'Each cut is an independent checkpoint. '
            'Do not modify scripts, use shell commands, inspect unrelated files, upload or publish. '
            'Return the real result and do not wait on the render.\n'+
            '\n\n'.join(f'STEP {i+1}:\n{script}' for i,script in enumerate(scripts)))
    args=[executable('codex'),'--ask-for-approval','never','exec','--sandbox','read-only','--skip-git-repo-check',
          '--ephemeral','--ignore-user-config','--json','-C',str(directory.resolve()),
          '-c','mcp_servers.davinci_resolve.command='+json.dumps(str(mcp)),
          '-c','mcp_servers.davinci_resolve.enabled_tools=["run_script_unsafe"]',
          '-c','mcp_servers.davinci_resolve.tools.run_script_unsafe.approval_mode="approve"','-']
    with events.open('w',encoding='utf8') as output:
        try:
            result=subprocess.run(args,input=prompt,stdout=output,stderr=subprocess.PIPE,encoding='utf8',
                                  timeout=cfg['editorial_timeout_seconds'],cwd=directory)
        except subprocess.TimeoutExpired:
            result=None
        finally:
            save_json(metrics,usage_from_events(events))
    completed=False; called=False; tool_error=None
    with events.open(encoding='utf8') as stream:
        for line in stream:
            try: event=json.loads(line)
            except json.JSONDecodeError: continue
            item=event.get('item',{})
            if item.get('type')=='mcp_tool_call' and item.get('tool') in ('run_script_unsafe','launch_resolve'):
                if item.get('tool')=='run_script_unsafe': called=True
                if event.get('type')=='item.completed':
                    if item.get('tool')=='run_script_unsafe' and item.get('status')=='completed': completed=True
                    for content in (item.get('result') or {}).get('content',[]):
                        message=content.get('text','')
                        try: response=json.loads(message)
                        except (ValueError,TypeError):
                            if isinstance(message,str) and message.lstrip().lower().startswith('error:'):
                                tool_error=message.strip()
                            continue
                        if isinstance(response,dict) and response.get('error'):
                            tool_error=str(response['error']).strip().splitlines()[-1]
                    if item.get('error'): tool_error=str(item['error'])
    if called and Path(data['receipt']).is_file(): return
    if tool_error: raise Pending(f'O MCP do Resolve interrompeu a operação: {tool_error}')
    if result is None or result.returncode: raise Pending('Codex não concluiu a chamada MCP do Resolve. Consulte os eventos locais.')
    if not completed: raise Pending('A chamada MCP do Resolve não foi confirmada pelo Codex. Consulte os eventos locais.')


def wait_render(job,receipt,progress_path=None):
    resolve=connect(); pm=resolve.GetProjectManager(); project=pm.GetCurrentProject()
    if (not project or project.GetName()!=receipt['project']) and not resolve.GetCurrentPage():
        project=pm.LoadProject(receipt['project'])
    if not project or project.GetName()!=receipt['project']:
        raise Pending(f'Abra no Resolve o projeto {receipt["project"]} e retome a produção.')
    identifier=receipt['render_id']; progress=progress_path or job.folder/'progresso.local.json'
    while True:
        status=project.GetRenderJobStatus(identifier)
        if not status: raise Pending('Job de render não encontrado no Resolve.')
        save_json(progress,{'name':job.read()['name'],'status':'resolve_render','mode':'resolve_mcp','render_status':status.get('JobStatus'),
                            'percent':status.get('CompletionPercentage'),'project':receipt['project']})
        if job.cancel.exists():
            if project.IsRenderingInProgress(): project.StopRendering()
            raise Pending('Render do Resolve cancelado pelo operador.')
        state=str(status.get('JobStatus','')).casefold()
        if state in ('complete','completed'): return
        if state in ('failed','cancelled','canceled','error') or not project.IsRenderingInProgress():
            raise Pending(f'O Resolve interrompeu o render: {status.get("JobStatus")}.')
        time.sleep(2)


def stop_owned(job):
    try:
        resolve=connect(); project=resolve.GetProjectManager().GetCurrentProject()
        if not project or not project.IsRenderingInProgress(): return
        for receipt in [job.phase('resolve')/'receipt.json',*job.phase('resolve').glob('*.receipt.json'),*job.phase('shorts').glob('*.receipt.json')]:
            if receipt.is_file():
                record=read_json(receipt)
                if project.GetName()==record['project'] and str(project.GetRenderJobStatus(record['render_id']).get('JobStatus','')).casefold()=='rendering':
                    project.StopRendering(); return
    except (OSError,ValueError,RuntimeError,AttributeError): pass


def build(job,data):
    folder=job.folder; name=data['name']; media=folder/'render'; media.mkdir(exist_ok=True)
    target=job.movie(data); target.parent.mkdir(exist_ok=True)
    temporary=target.with_name(target.stem+'.working.mp4')
    directory=job.phase('resolve'); directory.mkdir(exist_ok=True)
    receipt=directory/'receipt.json'
    original=job.root/'midia'/data['from_id'] if data.get('from_id') else None
    if data['config'].get('resolve_editorial') and not receipt.exists():
        from resolve_edit import editorial_render
        layout=manifest(folder,name,temporary,receipt,f'Tomoteros-{name[:55]}-{uuid.uuid4().hex[:8]}',original)
        editorial_render(job,data,layout,directory)
    if not receipt.exists():
        if temporary.exists(): temporary.replace(temporary.with_name(temporary.stem+'-'+uuid.uuid4().hex[:8]+'.partial.mp4'))
        project_name=f'Tomoteros-{name[:55]}-{uuid.uuid4().hex[:8]}'
        layout=manifest(folder,name,temporary,receipt,project_name,original)
        manifest_path=directory/'manifest.json'; save_json(manifest_path,layout)
        dispatch(directory,manifest_path,data['config'])
        if not receipt.exists(): raise Pending('O MCP não confirmou o início do render no Resolve. Consulte os eventos e retome.')
    record=read_json(receipt)
    if Path(record['output']).resolve()!=temporary.resolve(): raise Pending('Destino de render Resolve divergente.')
    wait_render(job,record)
    if not temporary.is_file(): raise Pending('Resolve informou conclusão, mas o MP4 não foi encontrado.')
    timeline=media/f'{name}.json'
    if data['config'].get('resolve_editorial') and data['config'].get('resolve_preflight') is False:
        from validacao import validated_export
        validated_export(temporary,timeline,folder/'render-validation.local.json')
    else:
        validate(temporary,read_json(timeline))
    temporary.replace(target)
    save_json(folder/'progresso.local.json',{'name':name,'status':'validado','mode':'resolve_mcp','project':record['project'],
                                           'size':target.stat().st_size,'mtime':target.stat().st_mtime_ns})


def build_short(job,data,name,segment,phrase,output):
    from shorts import normalize_short_audio, resolve_opening_lines, validate_short
    original=job.root/'midia'/data['from_id'] if data.get('from_id') else None
    source,video,_=resolve_source(job.folder,original); fps=Fraction(video['avg_frame_rate'])
    start,end=round(segment['start']*fps),round(segment['end']*fps); count=end-start
    if count<=0 or count>60*fps: raise Pending('Duração de Short inválida.')
    directory=job.phase('shorts'); directory.mkdir(exist_ok=True)
    receipt=directory/f'{name}.receipt.json'; temporary=output.with_name(output.stem+'.working.mp4')
    if not receipt.exists():
        # Render the opening card and portrait crop in Fusion, from the same source.
        rows=[{'frame':0,'text':line} for line in resolve_opening_lines(phrase)]
        card={'start':0,'end':min(count,round(3*fps)),'label':'','rows':rows,'size':52,'style':'destaque'}
        cut={'title':segment['title'],'in_frame':start,'out_frame':end,'frames':count,'timeline_frame':0,
             'cards':[card],'plates':[],'vertical':True,'source_size':[video['width'],video['height']]}
        media=job.folder/'render'; media.mkdir(exist_ok=True)
        layout={'project':f'Tomoteros-Short-{uuid.uuid4().hex[:10]}','timeline':name,'source':str(source.resolve()),
                'width':1080,'height':1920,'rate':'30' if fps==30 else '29.97','cuts':[cut],'total_frames':count,'vertical':True,
                'receipt':str(receipt.resolve()),'drt':str((media/f'{name}.drt').resolve()),'drp':str((media/f'{name}.drp').resolve()),
                'output_dir':str(temporary.parent.resolve()),'output_name':temporary.stem,'output':str(temporary.resolve())}
        if data['config'].get('resolve_editorial'):
            from resolve_edit import editorial_render
            editorial_render(job,data,layout,directory,prefix=f'short-{name.rsplit("-",1)[-1]}-')
        else:
            from pipeline import editorial_budget
            editorial_budget(job,data['config'])
            manifest_path=directory/f'{name}.manifest.json'; save_json(manifest_path,layout); dispatch(directory,manifest_path,data['config'])
        if not receipt.exists(): raise Pending('O MCP não confirmou o início do render do Short.')
    record=read_json(receipt)
    if Path(record['output']).resolve()!=temporary.resolve(): raise Pending('Destino do Short divergente.')
    wait_render(job,record,directory/f'{name}.progress.json')
    output_audio=output.with_suffix('.audio.working.mp4')
    voice=-16
    if data['config'].get('resolve_editorial'):
        from resolve_edit import plan_checkpoint
        checkpoint=plan_checkpoint(directory,data['config'],f'short-{name.rsplit("-",1)[-1]}-')
        voice=read_json(checkpoint)['plan']['voice_lufs']
    normalize_short_audio(temporary,output_audio,voice)
    validate_short(output_audio); output_audio.replace(output)
