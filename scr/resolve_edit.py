"""Editorial timeline contracts, draft review and approval before final delivery."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import uuid

from editor import command, preview, transcript, validate
from etapa_ia import Pending, decide, read_json, validate_schema, SCHEMAS
from fonte import save_json
from jsonio import replace_file
from resolve_native import COMPOSITION_REVISION, PORTRAIT_COMPOSITION_REVISION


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
    from resolve_worker import connect, dispatch, ensure_ready
    record=read_json(manifest_path); receipt=Path(record['receipt'])
    if not receipt.exists():
        if action in ('render_approved','preview_recovery','render_direct'):
            ensure_ready(directory,data['config'])
            resolve=connect()
            if action!='render_approved':
                from resolve_native import prepare, edit_cut, render_preview
                progress=prepare(resolve,manifest_path)
                for index in range(len(record['cuts'])):
                    if job.cancel.exists(): raise Pending('Montagem no Resolve cancelada pelo operador.')
                    if index not in progress['edited']:
                        edit_cut(resolve,manifest_path,index)
                if job.cancel.exists(): raise Pending('Render no Resolve cancelado pelo operador.')
                render_preview(resolve,manifest_path)
            else:
                from resolve_native import render_approved
                render_approved(resolve,manifest_path)
        else:
            editorial_budget(job,data['config'])
            dispatch(directory,manifest_path,data['config'],action)
    if not receipt.is_file(): raise Pending('O Resolve não confirmou o render da timeline editorial.')
    result=read_json(receipt)
    if any(result.get(k)!=record[k] for k in ('project','timeline','output')):
        raise Pending('O recibo MCP não corresponde à timeline editorial.')
    return result


def plan_checkpoint(directory,config,prefix=''):
    suffix='timeline-approved' if config.get('resolve_preflight',True) else 'timeline-render-plan'
    return directory/f'{prefix}{suffix}.local.json'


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
    save_json(plan_checkpoint(directory,data['config'],prefix),{'project':final['project'],'plan':plan,'manifest':path.name})
    dispatch_checked(job,data,directory,path,'render_direct')


def editorial_render(job,data,layout,directory,prefix=''):
    """Codex chooses a complete look, inspects rendered drafts, then approves delivery."""
    from resolve_worker import wait_render
    plan_dir=job.phase(prefix+'timeline'); plan_dir.mkdir(parents=True,exist_ok=True)
    fingerprint=hashlib.sha256(json.dumps({k:v for k,v in layout.items() if k!='project'},sort_keys=True).encode()).hexdigest()
    stamp=plan_dir/'input.local.json'
    if stamp.exists() and read_json(stamp)['fingerprint']!=fingerprint:
        raise Pending('A entrada da timeline editorial mudou; use um novo job para revisar o plano.')
    save_json(stamp,{'fingerprint':fingerprint})
    direct=not data['config'].get('resolve_preflight',True)
    result=plan_dir/'timeline.json'
    if direct and result.is_file():
        plan=read_json(result)
    else:
        revision_feedback=data.get('revision_feedback')
        context,images=plan_evidence(layout,plan_dir,include_source_cards=direct or bool(revision_feedback))
        context['requirements']={'text':'Use shade 1 on non-illustrated cards when the source has competing slides or captions. '
                                        'Shade 1 fully covers the source for the duration of the card.'}
        if direct:
            context['requirements']['render']='This plan will be applied directly at delivery resolution.'
        if revision_feedback:
            context['previous_review_issues']=revision_feedback
        plan=ask(job,data,'timeline',plan_dir,context,images)
    if direct:
        render_from_plan(job,data,layout,directory,prefix,plan)
        return
    max_revisions=data['config'].get('max_auto_revisions',1)
    stage='shorts' if layout.get('vertical') else 'render'
    recovery_previews=int(data.get('stages',{}).get(stage,{}).get('extra_preview',0))
    composition_revision=PORTRAIT_COMPOSITION_REVISION if layout.get('vertical') else COMPOSITION_REVISION
    for version in range(max_revisions+1):
        draft=apply_plan(layout,plan)
        # A native composition fix must not reuse a video or decision made
        # against the older implementation. The editorial plan stays reusable.
        stem=f'{prefix}preview-{composition_revision}-{version+1:02d}'
        path=directory/f'{stem}.manifest.json'; state=directory/f'{stem}.assembly.json'
        receipt=directory/f'{stem}.receipt.json'; output=directory/f'{stem}.mp4'
        if not path.exists() or (not state.exists() and not receipt.exists()):
            if draft.get('score'):
                draft['score']=str(prepare_score(draft['score'],plan['music_lufs']).resolve())
                draft['score_normalized']=True
            draft.update(project=f'Tomoteros-Draft-{uuid.uuid4().hex[:12]}',receipt=str(receipt.resolve()),
                         assembly_state=str(state.resolve()),output=str(output.resolve()),output_dir=str(directory.resolve()),output_name=stem,
                         drt=str((directory/f'{stem}.drt').resolve()),drp=str((directory/f'{stem}.drp').resolve()),
                         render_width=540 if layout.get('vertical') else 960,render_height=960 if layout.get('vertical') else 540)
            if output.exists(): raise Pending('Prévia existente sem recibo de montagem; preserve a edição e revise o job.')
            save_json(path,draft)
        else:
            saved=read_json(path)
            if saved['cuts']!=draft['cuts'] or saved['edit']!=draft['edit']:
                raise Pending('As decisões de uma prévia existente mudaram; use uma nova versão.')
            draft=saved
        action='preview_recovery' if version>max_revisions-recovery_previews else 'preview'
        record=dispatch_checked(job,data,directory,path,action)
        # A completed file alone is not sufficient while Resolve may still be writing it.
        report=directory/f'{stem}.validated.json'
        review_output=output.with_suffix('.audio.working.mp4') if layout.get('vertical') else output
        if not report.exists():
            wait_render(job,record,directory/f'{stem}.progress.json')
            if layout.get('vertical'):
                from shorts import normalize_short_audio
                normalize_short_audio(output,review_output,plan['voice_lufs'])
            fps=Fraction(30) if draft['rate']=='30' else Fraction(30000,1001)
            expected={'cuts':draft['cuts'],'fps':str(fps),'width':draft['render_width'],'height':draft['render_height']}
            result=validate(review_output,expected,aspect=(9,16) if layout.get('vertical') else (16,9))
            with review_output.open('rb') as stream: result['sha256']=hashlib.file_digest(stream,'sha256').hexdigest()
            save_json(report,result)
        else:
            with review_output.open('rb') as stream: checksum=hashlib.file_digest(stream,'sha256').hexdigest()
            if read_json(report).get('sha256')!=checksum:
                raise Pending('A prévia validada mudou; preserve a edição e revise o job.')
        review_dir=job.phase(prefix+f'timeline-review-{composition_revision}-{version+1:02d}'); review_dir.mkdir(parents=True,exist_ok=True)
        previews,frames=mosaics(review_output,select_frames(layout),review_dir,'frame')
        decision=ask(job,data,'timeline_review',review_dir,{'timeline':context,'plan':plan,'technical':read_json(report),'samples':frames},previews)
        if decision['decision']=='approved':
            if decision['plan']!=plan: raise Pending('A aprovação deve confirmar exatamente o plano mostrado na prévia.')
            final=deepcopy(layout); final.update(project=draft['project'])
            if draft.get('score_normalized'):
                final.update(score=draft['score'],score_normalized=True)
            final_path=directory/f'{prefix}approved.manifest.json'; save_json(final_path,final)
            save_json(directory/f'{prefix}timeline-approved.local.json',{'preview':str(review_output),'project':draft['project'],'plan':plan,'review':decision})
            dispatch_checked(job,data,directory,final_path,'render_approved')
            return
        if decision['decision']=='targeted_revision' and not prefix:
            save_json(job.folder/'preview-review.local.json',{'decision':'targeted_revision','issues':decision['issues'],
                      'limitations':decision['limitations'],'preview_images':[str(p.resolve()) for p in previews]})
            raise Pending('A revisão da prévia solicitou correção editorial dos trechos.')
        if decision['decision']!='adjust' or version>=max_revisions:
            problem=decision['issues'][0] if decision['issues'] else 'A decisão editorial requer avaliação humana.'
            raise Pending(f'A prévia requer intervenção: {problem}')
        if decision['plan']==plan: raise Pending('O Codex solicitou ajustes sem alterar o plano de edição.')
        plan=decision['plan']
