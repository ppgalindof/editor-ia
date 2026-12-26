"""Editorial timeline contracts, draft review and approval before final delivery."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from editor import command, preview, transcript
from etapa_ia import Pending, decide, read_json, validate_schema, SCHEMAS
from fonte import save_json
from jsonio import replace_file


def apply_plan(layout,plan):
    """Transfer the editor's choices to each existing cut, card and illustration."""
    validate_schema(plan,read_json(SCHEMAS/'timeline.json'))
    result=deepcopy(layout)
    result['edit']={key:plan[key] for key in ('voice_lufs','music_lufs','end_fade_frames')}
    if len(layout['cuts'])!=len(plan['cuts']):
        raise Pending('O plano editorial deve definir todos os cortes na ordem original.')
    def apply_cards(cards,choices):
        if len(cards)!=len(choices): raise Pending('O plano editorial deve definir todos os cartões na ordem original.')
        for card,choice in zip(cards,choices): card['edit']=choice
    for cut,choice in zip(result['cuts'],plan['cuts']):
        cut['edit']={key:choice[key] for key in ('camera_zoom','focus_x','focus_y')}
        apply_cards(cut['cards'],choice['cards'])
        if len(cut['plates'])!=len(choice['plates']): raise Pending('O plano editorial deve definir todas as ilustrações.')
        for plate,art in zip(cut['plates'],choice['plates']):
            plate['edit']={key:value for key,value in art.items() if key!='cards'}
            apply_cards(plate['cards'],art['cards'])
    return result


def prepare_score(path,target_lufs):
    """Apply the editor's requested soundtrack loudness before native import."""
    source=Path(path)
    # A fixed gain preserves the musical envelope; only the requested level changes.
    target=source.with_name(f'{source.stem}-lufs{target_lufs:g}.wav')
    if target.is_file(): return target
    measured=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-nostats','-i',str(source),
                             '-af','ebur128=peak=true','-f','null','-'],capture_output=True,encoding='utf8',errors='replace')
    report=measured.stderr.rsplit('Summary:',1)[-1]
    loudness=re.search(r'\bI:\s*([-+]?\d+(?:\.\d+)?)\s+LUFS',report)
    peak=re.search(r'\bPeak:\s*([-+]?\d+(?:\.\d+)?)\s+dBFS',report)
    if measured.returncode or not loudness or not peak:
        raise Pending('Não foi possível medir a intensidade da trilha auxiliar.')
    gain=target_lufs-float(loudness[1])
    if float(peak[1])+gain>-.5:
        raise Pending('O nível de música escolhido excede a margem de pico disponível. Revise o plano editorial.')
    temporary=target.with_suffix('.working.wav')
    command('ffmpeg','-nostdin','-v','error','-y','-i',source,'-af',f'volume={gain:.3f}dB','-c:a','pcm_s16le','-ar','48000','-ac','2',temporary)
    replace_file(temporary,target)
    return target


def select_frames(layout,source=False,include_source_cards=False):
    rate=Fraction(30) if layout['rate']=='30' else Fraction(30000,1001)
    frames=set()
    for cut in layout['cuts']:
        origin=cut['in_frame'] if source else cut['timeline_frame']
        length=cut['frames']
        frames.update(origin+min(length-1,round(length*f)) for f in (.08,.5,.92))
        if not source:
            for plate in cut['plates']:
                frames.add(origin+(plate['start']+plate['end'])//2)
        if not source or include_source_cards:
            cards=cut['cards'] if source else [*cut['cards'],*(c for plate in cut['plates'] for c in plate['cards'])]
            for card in cards:
                last=max((row['frame'] for row in card['rows']),default=card['start'])
                frames.add(origin+min(length-1,max(card['start'],(last+card['end'])//2)))
            ordered=sorted(cards,key=lambda card:card['start'])
            for outgoing,incoming in zip(ordered,ordered[1:]):
                if outgoing['end']==incoming['start']:
                    boundary=incoming['start']
                    frames.add(origin+max(outgoing['start'],boundary-12))
                    frames.add(origin+min(incoming['end']-1,boundary+12))
    return [round(float(frame/rate),3) for frame in sorted(frames)]


def mosaics(movie,times,directory,label):
    paths=[]; samples=[]
    for index in range(0,len(times),8):
        batch=times[index:index+8]
        path=directory/f'{label}-{index//8+1:02d}.jpg'
        if not path.is_file(): preview(movie,batch,path)
        paths.append(path); samples.append({'image':path.name,'times_seconds':batch})
    return paths,samples


def plan_evidence(layout,directory,include_source_cards=False):
    times=select_frames(layout,source=True,include_source_cards=include_source_cards)
    paths,samples=mosaics(layout['source'],times,directory,'source')
    artwork=list(dict.fromkeys(plate['path'] for cut in layout['cuts'] for plate in cut['plates']))
    art_samples=[]
    for index in range(0,len(artwork),8):
        batch=artwork[index:index+8]; path=directory/f'art-{index//8+1:02d}.jpg'
        if not path.is_file():
            with TemporaryDirectory(dir=directory) as temp:
                temp=Path(temp)
                for i,asset in enumerate(batch):
                    command('ffmpeg','-v','error','-i',asset,'-frames:v','1','-vf','scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2',temp/f'{i:02}.png')
                command('ffmpeg','-v','error','-i',temp/'%02d.png','-vf',f'tile=4x{(len(batch)+3)//4}', '-frames:v','1','-q:v','2',path)
        paths.append(path); art_samples.append({'image':path.name,'assets':[Path(asset).name for asset in batch]})
    cuts=deepcopy(layout['cuts'])
    folder=Path(layout['source']).parent
    rows=transcript(folder) if (folder/'transcript.jsonl').exists() else []
    fps=Fraction(30) if layout['rate']=='30' else Fraction(30000,1001)
    for cut in cuts:
        # Times in the transcript are continuous; the Resolve frame range
        # is rounded. Ignore sub-half-frame spill into the next word.
        cut['speech']=''.join(word for row in rows for at,_,word in row
                              if cut['in_frame']-.5<=at*fps<cut['out_frame']-.5).strip()
        for plate in cut['plates']: plate['path']=Path(plate['path']).name
    context={'canvas':[layout['width'],layout['height']],'fps':layout['rate'],'cuts':cuts,
             'source_samples':samples,'art_samples':art_samples,'music':bool(layout.get('score'))}
    return context,paths


def ask(job,data,phase,directory,context,images):
    from pipeline import editorial_budget
    directory.mkdir(parents=True,exist_ok=True)
    if data['config']['editorial_mode']=='codex' and not (directory/f'{phase}.json').exists():
        editorial_budget(job,data['config'])
    return decide(directory,phase,context,data['config'],images)


def dispatch_checked(job,data,directory,manifest_path,action):
    from pipeline import editorial_budget
    from resolve_worker import dispatch
    record=read_json(manifest_path); receipt=Path(record['receipt'])
    if not receipt.exists():
        if job.cancel.exists(): raise Pending('Montagem no Resolve cancelada pelo operador.')
        editorial_budget(job,data['config'])
        dispatch(directory,manifest_path,data['config'],action)
    if not receipt.is_file(): raise Pending('O Resolve não confirmou o render da timeline editorial.')
    result=read_json(receipt)
    if any(result.get(k)!=record[k] for k in ('project','timeline','output')):
        raise Pending('O recibo MCP não corresponde à timeline editorial.')
    return result


def plan_checkpoint(directory,config,prefix=''):
    direct=directory/f'{prefix}timeline-render-plan.local.json'
    legacy=directory/f'{prefix}timeline-approved.local.json'
    return legacy if legacy.is_file() and not direct.is_file() else direct


def render_from_plan(job,data,layout,directory,prefix,plan):
    final=apply_plan(layout,plan)
    path=directory/f'{prefix}direct.manifest.json'
    assembly=directory/f'{prefix}direct.assembly.json'
    final['assembly_state']=str(assembly.resolve())
    if final.get('score'):
        final['score']=str(prepare_score(final['score'],plan['music_lufs']).resolve())
        final['score_normalized']=True
    receipt=Path(final['receipt'])
    if path.is_file():
        saved=read_json(path)
        if dict(final,project=saved['project'])!=saved:
            raise Pending('O plano do render direto mudou desde o início da montagem.')
        if assembly.exists() or receipt.exists():
            final=saved
    elif Path(final['output']).exists() or assembly.exists():
        raise Pending('Render direto encontrado sem seu manifesto; confira o job antes de retomar.')
    if not assembly.exists() and not receipt.exists():
        if Path(final['output']).exists():
            raise Pending('Render direto encontrado sem recibo; confira o job antes de retomar.')
        save_json(path,final)
    save_json(directory/f'{prefix}timeline-render-plan.local.json',
              {'project':final['project'],'plan':plan,'manifest':path.name})
    dispatch_checked(job,data,directory,path,'render_direct')


def editorial_render(job,data,layout,directory,prefix=''):
    """Plan the native edit, then apply it and start the final render via Codex MCP."""
    plan_dir=job.phase(prefix+'timeline'); plan_dir.mkdir(parents=True,exist_ok=True)
    fingerprint=hashlib.sha256(json.dumps({k:v for k,v in layout.items() if k!='project'},sort_keys=True).encode()).hexdigest()
    stamp=plan_dir/'input.local.json'
    if stamp.exists() and read_json(stamp)['fingerprint']!=fingerprint:
        raise Pending('A entrada da timeline editorial mudou; confira o plano antes de renderizar.')
    save_json(stamp,{'fingerprint':fingerprint})
    result=plan_dir/'timeline.json'
    if result.is_file():
        plan=read_json(result)
    else:
        context,images=plan_evidence(layout,plan_dir,include_source_cards=True)
        context['requirements']={
            'text':'Use shade 1 on non-illustrated cards when the source has competing slides or captions. '
                   'Shade 1 fully covers the source for the duration of the card.',
            'render':'The edit will be applied directly at delivery resolution. Verify each cut, '
                     'graphic, caption and transition using the supplied source frames before returning.'
        }
        if data.get('revision_feedback'):
            context['previous_review_issues']=data['revision_feedback']
        plan=ask(job,data,'timeline',plan_dir,context,images)
    render_from_plan(job,data,layout,directory,prefix,plan)
