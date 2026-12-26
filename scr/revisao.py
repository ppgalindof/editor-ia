"""Bounded, local revision of an preview or rendered production."""
from fractions import Fraction
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

from alinhamento import compile_plan, resolve_selection
from catalogo import approved_path, approved_record
from editor import probe, transcript
from etapa_ia import Pending, read_json
from fonte import save_json


def revision_request(job,data):
    for stage,name in (('review','review.local.json'),('render','preview-review.local.json')):
        path=job.folder/name
        if data['stages'].get(stage,{}).get('status') in ('blocked','running') and path.is_file():
            review=read_json(path)
            if review['decision']=='targeted_revision': return stage,review
    return None


def pending_targeted(job,data):
    return (data.get('status')=='blocked' and automatic_revision_available(data)
            and revision_request(job,data) is not None)


def automatic_revision_available(data):
    config=data['config']
    return (config['editorial_mode']=='codex' and not data.get('reuse_name')
            and data.get('revision_count',0)<config.get('max_auto_revisions',2))


def revision_message(data,review):
    if automatic_revision_available(data):
        return 'Correção localizada encaminhada ao Codex.'
    limit=data['config'].get('max_auto_revisions',2)
    reason=('Limite de correções automáticas atingido' if data['config']['editorial_mode']=='codex'
            and not data.get('reuse_name') and data.get('revision_count',0)>=limit else 'Correção depende de intervenção')
    issue=next(iter(review.get('issues',[])),'Consulte o parecer editorial.')
    return f'{reason}. {issue}'


def validate_revision_selection(segments, corrected):
    # Adjacent cuts that already cover a continuous source range can be
    # merged. Preserve the original presentation order, including hooks.
    ranges=[]
    for segment in segments:
        start,end=segment['start'],segment['end']
        if ranges and ranges[-1][0]<=start<=ranges[-1][1]+.03:
            ranges[-1]=(ranges[-1][0],max(ranges[-1][1],end))
        else:
            ranges.append((start,end))
    if not corrected:
        raise Pending('A correção não contém trechos selecionados.')
    index=0
    previous_end=None
    for segment in corrected:
        while index<len(ranges) and not (
                ranges[index][0]-.5<=segment['start']<segment['end']<=ranges[index][1]+.5):
            index+=1
            previous_end=None
        if index==len(ranges):
            raise Pending('A correção ultrapassa os trechos originais ou altera sua ordem; exige revisão humana.')
        if previous_end is not None and segment['start']<previous_end-.03:
            raise Pending('A correção proposta contém cortes sobrepostos ou fora de ordem.')
        previous_end=segment['end']
    chronological=sorted(corrected,key=lambda s:s['start'])
    if any(b['start']<a['end']-.03 for a,b in zip(chronological,chronological[1:])):
        raise Pending('A correção proposta contém cortes sobrepostos.')


def prepare(job,data):
    from pipeline import Job, enqueue, editorial, assets_for, candidate_mosaics, config, source_frame_record, short_candidates, editorial_budget, revision_preparation_tokens
    from etapa_ia import decide
    f=job.folder; settings=dict(config(),**data['config']); settings['render_backend']='resolve_mcp'
    settings['resolve_preflight']=data['config'].get('resolve_preflight',True)
    directory=job.phase('revision'); directory.mkdir(exist_ok=True)
    segments=read_json(f/'resolved.local.json')
    selection=read_json(f/'editorial.local.json'); direction=read_json(f/'direction.local.json')
    blocks=read_json(f/'transcript.compact.local.json')
    selected_blocks=[b for b in blocks if any((s['start']-60)<(int(b['id'][1:])+1)*60 and int(b['id'][1:])*60<s['end']+60 for s in segments)]
    candidates=assets_for(job,data,segments)
    existing_ids={s['asset_id'] for s in direction['scenes'] if s['asset_id']}|{direction['thumbnail']['asset_id']}
    known={item['id'] for group in candidates.values() for item in group}
    for identifier in sorted(existing_ids-known):
        if identifier:
            item=source_frame_record(job,identifier) if identifier.startswith('source-frame-') else approved_record(job.root,identifier)
            candidates.setdefault('existing',[]).append({k:item[k] for k in ('id','title','author','license','source_url','evidence_url','attribution','restrictions','tags','width','height')})
    mosaics=candidate_mosaics(job,candidates,directory=directory)
    stage,review=revision_request(job,data)
    preview_images=review.pop('preview_images',[])
    context={'review':review,'selection':selection,'direction':direction,
             'metadata':read_json(f/'publicacao.local.json'),'segments':segments,'blocks':selected_blocks,'candidates':candidates,
             'requirements':{'long_max_seconds':600,'short_required':'shorts' in data['formats'],'short_max_seconds':59.8,
                             'thumbnail_preference':'Use the historico template modeled after King of the Jews, with a distinct licensed image or clear source frame.'}}
    if stage=='render':
        evidence=[Path(p) for p in preview_images]
    else:
        qa=read_json(f/'validacao.local.json')
        samples=[f/sample['image'] for sample in qa.get('review_samples',[])]
        evidence=[*(samples or [f/'qa-mosaic.working.jpg']),job.cover(data)]
        for short in read_json(f/'shorts-result.local.json'):
            evidence.append(Path(short['preview']))
            if short.get('cover'): evidence.append(job.root/short['cover'])
    images=[*evidence,*mosaics]
    proposal=editorial(job,'revision',context,settings,images)
    rows=transcript(f); video,_,duration=probe(f/'source.mp4'); fps=Fraction(video['avg_frame_rate'])
    selected_ids={item['id'] for group in candidates.values() for item in group}
    def validate_proposal(proposal):
        corrected=resolve_selection(rows,proposal['selection'],duration)
        validate_revision_selection(segments,corrected)
        if sum(s['end']-s['start'] for s in corrected)>600:
            raise ValueError('A versão corrigida ainda excede 600 segundos.')
        if 'shorts' in data['formats'] and not short_candidates(rows,proposal['selection'],corrected,duration):
            raise ValueError('Falta candidato de Short válido dentro da versão corrigida.')
        direction=proposal['direction']; thumbnail=direction['thumbnail']
        used={s['asset_id'] for s in direction['scenes'] if s['asset_id']}|{thumbnail['asset_id']}
        if not thumbnail['asset_id'] or not used<=selected_ids or not 1<=len(thumbnail['headline'])<=3:
            raise Pending('Correção visual não contém uma capa e ativos aprovados.')
        thumbnail['template']='historico'
        with TemporaryDirectory(dir=directory) as tmp:
            compile_plan(Path(tmp),rows,corrected,direction,lambda asset:approved_path(job.root,asset),duration,fps)
        return direction
    try:
        direction=validate_proposal(proposal)
    except ValueError as exc:
        repair=job.phase('revision-repair')
        if not (repair/'revision.json').exists(): editorial_budget(job,settings,preparing_revision=True)
        proposal=decide(repair,'revision',dict(context,previous_decision=proposal,validation_error=str(exc)),settings,images,job.root)
        direction=validate_proposal(proposal)
    count=data.get('revision_count',0)+1
    suffix=hashlib.sha256(job.id.encode()).hexdigest()[:12]
    identifier=f'revision-{suffix}-{count}'
    child=Job(job.root,identifier)
    if not child.state.exists():
        name=f'{data["name"]}-v{count+1}'
        enqueue(job.root,identifier,name,from_id=job.id,settings=settings,formats=data['formats'],publish=data['publish'])
    child_data=child.read()
    child_data.update(credits_deferred=bool(data.get('credits_deferred') or data.get('file')),revision_count=count,
                      publish_short=data.get('publish_short',False),
                      revision_feedback=review['issues'],
                      revision_parent=job.id,revision_preparation_tokens=revision_preparation_tokens(job),
                      prior_auxiliary_tokens=data.get('prior_auxiliary_tokens',0)+sum(read_json(p).get('auxiliary',0) for p in job.control.glob('*/*.metrics.json')))
    child.save(child_data)
    for phase,decision in [('selection',proposal['selection']),('direction',direction),('metadata',proposal['metadata']),
                           ('creative',{'direction':direction,'metadata':proposal['metadata']})]:
        target=child.phase(phase); target.mkdir(exist_ok=True)
        if not (target/f'{phase}.json').exists(): save_json(target/f'{phase}.json',decision)
    cover_times=f/'short-cover-times.local.json'
    if cover_times.is_file() and not (child.folder/'short-cover-times.local.json').exists():
        chosen_times=read_json(cover_times)
        candidates_before=short_candidates(rows,selection,segments,duration)
        corrected=resolve_selection(rows,proposal['selection'],duration)
        candidates_after=short_candidates(rows,proposal['selection'],corrected,duration)
        times={str(i):chosen_times[str(i)] for i,(before,after) in enumerate(zip(candidates_before,candidates_after),1)
               if str(i) in chosen_times
               and (before['start'],before['end'])==(after['start'],after['end'])}
        if times:
            child.folder.mkdir(exist_ok=True)
            save_json(child.folder/'short-cover-times.local.json',times)
    data['revision_job']=identifier; job.save(data)
    return child
