"""Persistent local production queue. The model is called only at editorial decisions."""
import argparse
from contextlib import contextmanager
from datetime import UTC, datetime
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

from alinhamento import compact, compile_plan, resolve_selection
from ambiente import powershell
from catalogo import approved_path, approved_record, search, register
from editor import probe, transcript, transcribe, preview, validate, command
from etapa_ia import decide, read_json, EditorialTimeout, Pending
from fonte import canonical, ingest, save_json
from jsonio import replace_file
from montagem_canal import build, parse

ROOT=Path(__file__).resolve().parents[1]
DEFAULT=ROOT/'config/pipeline.example.json'
STAGES=('source','transcript','selection','direction','metadata','plan','render','thumbnail','shorts','qa','review','publish')
CREDIT_FIELDS=('title','preacher','church','preached','source')


def stamp(): return datetime.now(UTC).isoformat()


def digest(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle,'sha256').hexdigest()


def simple(value):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',value):
        raise ValueError('Use identificadores simples (ASCII).')
    return value


def config(overrides=None):
    result=read_json(DEFAULT)
    if overrides:
        extra=read_json(overrides)
        if extra.keys()-result.keys():
            raise ValueError('Configuração contém campos desconhecidos.')
        result.update(extra)
    if result['editorial_mode'] not in ('manual','codex') or any(type(result[k]) is not int or result[k]<=0 for k in
            ('stage_timeout_seconds','render_stall_seconds','editorial_timeout_seconds','resolve_startup_timeout_seconds','max_attempts','max_prompt_chars')):
        raise ValueError('Configuração de pipeline inválida.')
    if any(type(result[k]) is not int or result[k]<0 for k in ('max_auxiliary_tokens','max_revision_auxiliary_tokens')):
        raise ValueError('O limite editorial deve ser zero ou um inteiro positivo.')
    if any(type(result[key]) is not bool for key in ('publish','whisper_cpu','resolve_editorial','resolve_preflight')):
        raise ValueError('Configuração booleana inválida.')
    if result['render_backend'] not in ('resolve_mcp','ffmpeg') or type(result['max_auto_revisions']) is not int or not 0<=result['max_auto_revisions']<=2:
        raise ValueError('Configuração de render ou de revisões inválida.')
    for field in ('model_by_phase','reasoning_by_phase'):
        if not isinstance(result[field],dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in result[field].items()):
            raise ValueError('Configuração editorial por fase inválida.')
    return result


class Job:
    def __init__(self,root,identifier):
        self.root=Path(root).resolve()
        self.id=simple(identifier)
        self.control=self.root/'.local/pipeline/jobs'/self.id
        self.state=self.control/'state.json'
        self.cancel=self.control/'cancel'
        self.folder=self.root/'midia'/self.id

    def read(self): return read_json(self.state)
    def save(self,data): save_json(self.state,data)
    def movie(self,data): return self.root/'exports'/f'{data["name"]}.mp4'
    def cover(self,data): return self.root/'thumbnails'/f'{data["name"]}-thumbnail.jpg'
    def phase(self,name): return self.control/name


def enqueue(root, identifier, name, url=None, from_id=None, reuse_name=None, settings=None,
            formats=('long',), publish=False, dry_run=False, file=None, credits=None):
    job=Job(root,identifier)
    simple(name)
    if sum(map(bool,(url,from_id,file)))!=1 or 'long' not in formats or set(formats)-{'long','shorts'}:
        raise ValueError('Informe URL, arquivo local ou fonte existente, e formatos long ou long,shorts.')
    if file and not Path(file).is_file():
        raise ValueError('Arquivo de vídeo não encontrado.')
    if credits and not Path(credits).is_file():
        raise ValueError('Arquivo de créditos não encontrado.')
    if from_id:
        simple(from_id)
        if from_id==identifier:
            raise ValueError('Use outro ID para o novo job; a produção anterior será preservada.')
    if reuse_name:
        simple(reuse_name)
        if not from_id or reuse_name==name:
            raise ValueError('Reuso de plano exige origem local e nome novo de exportação.')
        if publish:
            raise ValueError('Reuso de edição existente é local para evitar nova publicação.')
    data={'version':'0.6.4','id':identifier,'name':name,'url':canonical(url) if url else None,
          'file':str(Path(file).resolve()) if file else None,'credits_file':str(Path(credits).resolve()) if credits else None,
          'credits_deferred':bool(file),
          'from_id':from_id,'reuse_name':reuse_name,'formats':list(formats),'config':settings or config(),
          'publish':bool(publish),'publish_short':bool(publish and 'shorts' in formats),
          'created_at':stamp(),'status':'queued','stages':{}}
    if dry_run:
        return data
    if job.folder.exists() or job.movie(data).exists() or job.cover(data).exists():
        raise ValueError('ID ou nome já utilizado; preserve a produção existente.')
    if any(read_json(path).get('name')==name for path in job.control.parent.glob('*/state.json')):
        raise ValueError('Nome já reservado por outro job.')
    job.control.mkdir(parents=True,exist_ok=False)
    job.save(data)
    return data


@contextmanager
def exclusive(root):
    path=Path(root)/'.local/pipeline/worker.lock'
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+b') as lock:
        try:
            if os.name=='nt':
                import msvcrt
                lock.seek(0); msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError('Outro worker local está executando.') from exc
        yield


def copy(source,target):
    if not source.is_file():
        raise Pending(f'Arquivo de origem ausente: {source.name}')
    if target.exists():
        if digest(source)!=digest(target):
            raise Pending(f'Arquivo local diferente, preservado: {target.name}')
        return
    temp=target.with_suffix('.working'+target.suffix)
    shutil.copy2(source,temp)
    replace_file(temp,target)


def selected_text(rows, cuts):
    return [{'start':a,'end':b,'title':title,'text':''.join(word for row in rows for at,_,word in row if a<=at<b).strip()}
            for a,b,title in cuts]


def revision_preparation_tokens(job):
    return sum(read_json(path).get('auxiliary',0)
               for phase in ('revision','revision-repair')
               for path in job.phase(phase).glob('*.metrics.json'))


def editorial_budget(job,cfg,preparing_revision=False):
    production_limit=cfg['max_auxiliary_tokens']
    revision_limit=cfg.get('max_revision_auxiliary_tokens',production_limit)
    if preparing_revision:
        if revision_limit and revision_preparation_tokens(job)>=revision_limit:
            raise Pending('Orçamento da correção editorial atingido; forneça decisão manual ou revise a configuração.')
        return
    if not (production_limit or revision_limit):
        return
    data=job.read()
    revised=bool(data.get('revision_parent'))
    limit=revision_limit if revised else production_limit
    if not limit:
        return
    spent=sum(read_json(path).get('auxiliary',0) for path in job.control.glob('*/*.metrics.json')
              if path.parent.name not in ('revision','revision-repair'))
    if revised:
        spent+=data.get('revision_preparation_tokens',0)
    if spent>=limit:
        budget='da versão corrigida' if revised else 'editorial auxiliar'
        raise Pending(f'Orçamento {budget} atingido; forneça decisão manual ou revise a configuração.')


def editorial(job,phase,context,cfg,images=()):
    if cfg['editorial_mode']=='codex' and not (job.phase(phase)/f'{phase}.json').exists():
        editorial_budget(job,cfg,preparing_revision=phase=='revision')
    return decide(job.phase(phase),phase,context,cfg,images,job.root)


def short_candidates(rows,selection,segments,duration):
    candidates=[]
    for item in selection['short_candidates']:
        try:
            segment=resolve_selection(rows,{'segments':[item]},duration)[0]
        except ValueError:
            continue
        if 0<segment['end']-segment['start']<=59.8 and any(
                cut['start']<=segment['start'] and segment['end']<=cut['end'] for cut in segments):
            candidates.append(segment)
    return candidates


def editorial_selection(job,data,rows,duration,context):
    cfg=data['config']
    result=editorial(job,'selection',context,cfg)
    def validate_selection(decision):
        segments=resolve_selection(rows,decision,duration)
        length=sum(s['end']-s['start'] for s in segments)
        if not segments or length>600:
            raise ValueError(f'Seleção de {length:.1f}s; limite de 600s.')
        if 'shorts' in data['formats'] and not short_candidates(rows,decision,segments,duration):
            raise ValueError('Falta um Short autossuficiente de até 59,8s dentro de um corte principal.')
        return segments
    try:
        return result,validate_selection(result)
    except ValueError as exc:
        if cfg['editorial_mode']!='codex': raise
        directory=job.phase('selection-repair')
        if not (directory/'selection.json').exists(): editorial_budget(job,cfg)
        corrected=decide(directory,'selection',dict(context,previous_decision=result,validation_error=str(exc)),cfg,root=job.root)
        return corrected,validate_selection(corrected)


def source_frame(job,identifier):
    match=re.fullmatch(r'source-frame-(\d+)',identifier)
    if not match: return None
    at=int(match[1])/1000
    path=job.folder/f'{identifier}.jpg'
    if not path.exists():
        _,_,duration=probe(job.folder/'source.mp4')
        if not 0<=at<duration: raise ValueError('Frame de capa fora da gravação.')
        command('ffmpeg','-nostdin','-v','error','-y','-ss',at,'-i',job.folder/'source.mp4','-frames:v','1','-q:v','2',path)
    return path


def thumbnail_path(job,identifier,mark=False):
    return source_frame(job,identifier) or approved_path(job.root,identifier,job.id if mark else None)


def source_frame_record(job,identifier):
    path=source_frame(job,identifier)
    stream=json.loads(command('ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height',
                              '-of','json',path))['streams'][0]
    return {'id':identifier,'title':f'Real source frame at {int(identifier.rsplit("-",1)[1])/1000:.3f}s',
            'author':'Original recording','license':'Source recording',
            'source_url':'','evidence_url':'','attribution':'','restrictions':'Thumbnail for this sermon only',
            'tags':'real preacher frame','width':stream['width'],'height':stream['height']}


def recent_thumbnails(job):
    records=[]
    files=sorted((job.root/'midia').glob('*/direction.local.json'),key=lambda p:p.stat().st_mtime,reverse=True)
    for path in files:
        if path.parent==job.folder: continue
        thumbnail=read_json(path).get('thumbnail')
        if thumbnail:
            records.append({key:thumbnail[key] for key in ('asset_id','template','headline')})
        if len(records)>=8: break
    return records


def assets_for(job, data, segments):
    selected=read_json(job.folder/'editorial.local.json')
    by_id={s['id']:s for s in selected['segments']}
    result={}
    for segment in segments:
        theme=by_id[segment['id']]['theme']
        candidates=search(job.root,theme,5)
        result[segment['id']]=[{k:c[k] for k in ('id','title','author','license','source_url','evidence_url','attribution','restrictions','tags','width','height')} for c in candidates]
    # Each sermon supplies its own real thumbnail choices, independent of
    # repeated artwork in the shared catalogue.
    _,_,duration=probe(job.folder/'source.mp4')
    identifiers=[f'source-frame-{int(duration*fraction*1000)}' for fraction in (.18,.43,.72)]
    result['thumbnail_frames']=[source_frame_record(job,identifier) for identifier in identifiers]
    return result


def candidate_mosaics(job,candidates,directory=None):
    from tempfile import TemporaryDirectory
    directory=directory or job.phase('direction'); directory.mkdir(exist_ok=True)
    identifiers=list(dict.fromkeys(item['id'] for group in candidates.values() for item in group))
    for group in candidates.values():
        for item in group: item['preview_index']=identifiers.index(item['id'])+1
    mosaics=[]
    for start in range(0,len(identifiers),16):
        chunk=identifiers[start:start+16]
        with TemporaryDirectory(dir=directory) as temp:
            path=Path(temp)
            for index,identifier in enumerate(chunk):
                command('ffmpeg','-v','error','-i',source_frame(job,identifier) or approved_path(job.root,identifier),'-vf',
                        'scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2',
                        '-frames:v','1',path/f'{index:02d}.png')
            output=directory/f'candidates-{start//16+1:02d}.jpg'
            command('ffmpeg','-v','error','-y','-i',path/'%02d.png','-vf',f'tile=4x{(len(chunk)+3)//4}',
                    '-frames:v','1','-q:v','3',output)
            mosaics.append(output)
    return mosaics


def output_files(stage,job,data):
    f=job.folder
    paths={'source':[f/'source.mp4',f/'creditos.json'], 'transcript':[f/'transcript.jsonl',f/'transcript.compact.local.json'],
           'selection':[f/'resolved.local.json'], 'direction':[f/'direction.local.json'],
           'metadata':[f/'publicacao.local.json'], 'plan':[f/'plano.txt'], 'render':[job.movie(data),f/'render'/f'{data["name"]}.xml'],
           'thumbnail':[job.cover(data)],'shorts':[f/'shorts-result.local.json'],
           'qa':[f/'validacao.local.json',f/'qa-mosaic.working.jpg'], 'review':[f/'review.local.json'],
           'publish':[f/'publication-result.local.json']}
    if stage=='source' and data.get('credits_deferred'):
        return [f/'source.mp4']
    if stage=='render' and data['config'].get('render_backend')=='resolve_mcp':
        result=[job.movie(data),f/'render'/f'{data["name"]}.drt',f/'render'/f'{data["name"]}.drp',f/'render'/f'{data["name"]}.json']
        if data['config'].get('resolve_editorial'):
            from resolve_edit import plan_checkpoint
            result.append(plan_checkpoint(job.phase('resolve'),data['config']))
        return result
    return paths[stage]


def stage_outputs(stage,job,data):
    paths=output_files(stage,job,data)
    if stage=='qa' and (job.folder/'validacao.local.json').exists():
        samples=read_json(job.folder/'validacao.local.json').get('review_samples',[])
        paths.extend(job.folder/sample['image'] for sample in samples[1:])
    if stage=='shorts' and (job.folder/'shorts-result.local.json').exists():
        for item in read_json(job.folder/'shorts-result.local.json'):
            paths.append(job.root/item['path'])
            if item.get('cover'): paths.append(job.root/item['cover'])
            if data['config'].get('render_backend')=='resolve_mcp':
                stem=Path(item['path']).stem
                paths.extend(job.folder/'render'/f'{stem}.{ext}' for ext in ('drp','drt'))
                if data['config'].get('resolve_editorial'):
                    from resolve_edit import plan_checkpoint
                    paths.append(plan_checkpoint(job.phase('shorts'),data['config'],f'short-{stem.rsplit("-",1)[-1]}-'))
    if stage=='plan' and (job.folder/'plano.txt').exists():
        for line in (job.folder/'plano.txt').read_text(encoding='utf-8-sig').splitlines():
            if line.startswith('@ '):
                paths.append(job.folder/line.split(maxsplit=3)[3])
    if stage=='selection' and (job.folder/'editorial.local.json').exists():
        paths.append(job.folder/'editorial.local.json')
    if stage=='direction' and (job.folder/'metadata-proposal.local.json').exists():
        paths.append(job.folder/'metadata-proposal.local.json')
    return {str(path.relative_to(job.root)).replace('\\','/'):digest(path) for path in paths if path.is_file()}


def finalize_resolve_short(job,data,name,segment,phrase,output):
    from resolve_worker import build_short
    from shorts import validate_short

    directory=job.phase('shorts')
    directory.mkdir(exist_ok=True)
    staged=directory/output.name
    archived_raw=staged.with_suffix('.working.mp4')
    legacy_raw=output.with_suffix('.working.mp4')
    receipt=directory/f'{name}.receipt.json'
    if not output.exists():
        if receipt.exists() and Path(read_json(receipt)['output']).resolve()==legacy_raw.resolve():
            if archived_raw.is_file() and not legacy_raw.exists():
                archived_raw.replace(legacy_raw)
            build_short(job,data,name,segment,phrase,output)
        else:
            if staged.is_file():
                validate_short(staged)
            else:
                build_short(job,data,name,segment,phrase,staged)
            staged.replace(output)
    else:
        validate_short(output)
    if legacy_raw.is_file() and not archived_raw.exists():
        legacy_raw.replace(archived_raw)


def run_stage(job,stage,data):
    f=job.folder; cfg=data['config']; f.mkdir(parents=True,exist_ok=True)
    recovery_previews=int(data.get('stages',{}).get(stage,{}).get('extra_preview',0))
    if recovery_previews:
        limit=cfg['max_auxiliary_tokens']
        reserve=cfg.get('max_revision_auxiliary_tokens',limit)
        cfg=dict(cfg,max_auto_revisions=cfg.get('max_auto_revisions',1)+recovery_previews,
                 max_auxiliary_tokens=limit+reserve if limit and reserve else 0,
                 max_revision_auxiliary_tokens=reserve*2)
        data=dict(data,config=cfg)
    original=job.root/'midia'/data['from_id'] if data.get('from_id') else None
    reuse=data.get('reuse_name')
    if stage=='source':
        if original:
            for name in ('source.mp4','creditos.json'):
                copy(original/name,f/name)
            # The original transcription may be shared only with the identical source.
            if (original/'transcript.jsonl').exists():
                record=original/'transcript.local.json'
                if record.exists() and read_json(record).get('source') != [(original/'source.mp4').stat().st_size,(original/'source.mp4').stat().st_mtime_ns]:
                    raise Pending('A transcrição da origem não corresponde à gravação.')
                if not record.exists() or read_json(record).get('model')==cfg['whisper_model']:
                    copy(original/'transcript.jsonl',f/'transcript.jsonl')
                    saved=read_json(record) if record.exists() else {}
                    local_source=f/'source.mp4'
                    saved.update(source=[local_source.stat().st_size,local_source.stat().st_mtime_ns],
                                 source_sha256=digest(local_source),model=cfg['whisper_model'],reused_from=data['from_id'])
                    save_json(f/'transcript.local.json',saved)
        elif data.get('file'):
            copy(Path(data['file']),f/'source.mp4')
            if not (f/'creditos.json').exists():
                if data.get('credits_file'):
                    copy(Path(data['credits_file']),f/'creditos.json')
                else:
                    save_json(f/'creditos.json',dict.fromkeys(CREDIT_FIELDS,''))
        else:
            ingest(f,data['url'])
        video,audio,duration=probe(f/'source.mp4')
        credits=read_json(f/'creditos.json')
        if not video or not audio or duration<=0:
            raise Pending('A gravação não contém vídeo e áudio utilizáveis.')
        if not data.get('file') and not data.get('credits_deferred') and any(not credits.get(k) for k in CREDIT_FIELDS):
            raise Pending('Créditos incompletos. Revise os dados oficiais no diretório do job.')
    elif stage=='transcript':
        try:
            transcribe(f,cfg['whisper_model'],cfg['whisper_cpu'])
        except RuntimeError as exc:
            if cfg['whisper_cpu'] or not re.search(r'cuda|cudnn|cublas|out of memory',str(exc),re.I):
                raise
            print('CUDA indisponível; transcrição local retomada em CPU.')
            transcribe(f,cfg['whisper_model'],True)
        rows=transcript(f)
        if not rows or any(not row or any(a<0 or b<a for a,b,_ in row) for row in rows):
            raise Pending('Transcrição inválida.')
        save_json(f/'transcript.compact.local.json',compact(rows))
    elif stage=='selection':
        rows=transcript(f); v,_,duration=probe(f/'source.mp4')
        if reuse:
            copy(original/'plano.txt',f/'plano.txt')
            for line in (f/'plano.txt').read_text(encoding='utf-8-sig').splitlines():
                if line.startswith('@ '):
                    asset=line.split(maxsplit=3)[3]; copy(original/asset,f/asset)
            cuts,_,_=parse(f,duration,Fraction(v['avg_frame_rate']))
            segments=[dict(s,id=f'clip-{i+1:02d}') for i,s in enumerate(selected_text(rows,cuts))]
            save_json(f/'resolved.local.json',segments)
        else:
            context={'credits':read_json(f/'creditos.json'),'blocks':read_json(f/'transcript.compact.local.json')}
            result,segments=editorial_selection(job,data,rows,duration,context)
            if not segments:
                raise Pending('Seleção editorial vazia.')
            save_json(f/'editorial.local.json',result)
            save_json(f/'resolved.local.json',segments)
    elif stage=='direction':
        if reuse:
            save_json(f/'direction.local.json',{'reuse':reuse})
        else:
            segments=read_json(f/'resolved.local.json')
            candidates=assets_for(job,data,segments)
            images=candidate_mosaics(job,candidates)
            context={'credits':read_json(f/'creditos.json'),'segments':segments,'candidates':candidates,
                     'recent_thumbnails':recent_thumbnails(job),
                     'preview_order':'four columns, row-major; preview_index starts at 1'}
            phase='creative' if cfg['editorial_mode']=='codex' and cfg.get('combine_direction_metadata',True) else 'direction'
            proposal=editorial(job,phase,context,cfg,images)
            def validate_direction(proposal):
                from tempfile import TemporaryDirectory
                result=proposal.get('direction',proposal)
                thumbnail=result['thumbnail']['asset_id']
                if not thumbnail:
                    raise Pending('Falta candidato de capa aprovado.')
                if not thumbnail.startswith('source-frame-') and not data.get('revision_parent') and any(item['asset_id']==thumbnail for item in context['recent_thumbnails']):
                    raise ValueError('A fotografia ou obra da capa foi usada recentemente; escolha outro candidato.')
                result['thumbnail']['template']='historico'
                for scene in result['scenes']:
                    if scene['asset_id']: approved_path(job.root,scene['asset_id'])
                thumbnail_path(job,thumbnail)
                video,_,duration=probe(f/'source.mp4')
                with TemporaryDirectory(dir=job.control) as tmp:
                    compile_plan(Path(tmp),transcript(f),segments,result,lambda asset:approved_path(job.root,asset),
                                 duration,Fraction(video['avg_frame_rate']))
                return result
            try:
                result=validate_direction(proposal)
            except ValueError as exc:
                if cfg['editorial_mode']!='codex' or data.get('revision_parent'): raise
                directory=job.phase(f'{phase}-repair')
                if not (directory/f'{phase}.json').exists(): editorial_budget(job,cfg)
                proposal=decide(directory,phase,dict(context,previous_decision=proposal,validation_error=str(exc)),cfg,images,job.root)
                result=validate_direction(proposal)
            if phase=='creative':
                save_json(f/'metadata-proposal.local.json',proposal['metadata'])
            save_json(f/'direction.local.json',result)
    elif stage=='metadata':
        if reuse:
            copy(original/'publicacao.local.json',f/'publicacao.local.json')
        else:
            direction=read_json(f/'direction.local.json')
            thumbnail=direction['thumbnail']['asset_id']
            selected=list(dict.fromkeys([s['asset_id'] for s in direction['scenes'] if s['asset_id']]
                                        +([thumbnail] if not thumbnail.startswith('source-frame-') else [])))
            candidates=[approved_record(job.root,asset) for asset in selected]
            evidence=[{k:c[k] for k in ('id','title','author','license','source_url','evidence_url','attribution','restrictions')} for c in candidates]
            proposal=f/'metadata-proposal.local.json'
            result=read_json(proposal) if proposal.exists() else editorial(job,'metadata',{'credits':read_json(f/'creditos.json'),'segments':read_json(f/'resolved.local.json'),
                         'direction':direction,'asset_evidence':evidence},cfg)
            for item in evidence:
                credit=item['attribution'] or f'{item["author"]}, {item["title"]} ({item["license"]}) — {item["source_url"]}'
                if credit not in result['descricao']:
                    result['descricao']+='\n'+credit
            save_json(f/'publicacao.local.json',result)
        from youtube import write_metadata_bundle
        write_metadata_bundle(f,job.root/'metadados'/data['name'],require_credits=not data.get('credits_deferred'))
    elif stage=='plan':
        v,_,duration=probe(f/'source.mp4')
        fps=Fraction(v['avg_frame_rate'])
        if not reuse:
            compile_plan(f,transcript(f),read_json(f/'resolved.local.json'),read_json(f/'direction.local.json'),
                         lambda asset:approved_path(job.root,asset,job.id),duration,fps)
        parse(f,duration,fps)
    elif stage=='render':
        if job.movie(data).exists():
            progress=read_json(f/'progresso.local.json')
            if progress.get('status')!='validado' or progress.get('name')!=data['name'] or progress.get('size')!=job.movie(data).stat().st_size:
                raise Pending('Exportação existente sem checkpoint compatível; preservada.')
            validate(job.movie(data),read_json(f/'render'/f'{data["name"]}.json'))
        elif cfg.get('render_backend')=='resolve_mcp':
            from resolve_worker import build as build_resolve
            if not (job.phase('resolve')/'receipt.json').exists(): editorial_budget(job,cfg)
            build_resolve(job,data)
        else:
            build(f.relative_to(job.root),data['name'])
    elif stage=='thumbnail':
        job.cover(data).parent.mkdir(exist_ok=True)
        if reuse:
            previous=job.root/'thumbnails'/f'{reuse}-thumbnail.jpg'
            if not previous.is_file(): previous=job.root/'exports'/f'{reuse}-thumbnail.jpg'
            copy(previous,job.cover(data))
        else:
            choice=read_json(f/'direction.local.json')['thumbnail']
            path=thumbnail_path(job,choice['asset_id'],mark=True)
            if not 1<=len(choice['headline'])<=3:
                raise Pending('Capa deve ter de uma a três linhas.')
            if not job.cover(data).exists():
                # Bind parameters in PowerShell with array syntax from JSON, never shell interpolation.
                request=job.control/'thumbnail-request.json'
                save_json(request,dict(choice,template='historico',image=str(path),output=str(job.cover(data))))
                command(powershell(),'-NoProfile','-ExecutionPolicy','Bypass','-File',ROOT/'scr/pipeline-thumbnail.ps1',request)
    elif stage=='shorts':
        made=[]
        if 'shorts' in data['formats']:
            if reuse:
                raise Pending('Selecione candidatos a Shorts no contrato editorial do job.')
            from shorts import render_short,validate_short,opening_card,short_title,short_cover
            selection=read_json(f/'editorial.local.json')
            title_fallback=read_json(f/'publicacao.local.json')['titulo']
            _,_,duration=probe(f/'source.mp4')
            candidates=short_candidates(transcript(f),selection,read_json(f/'resolved.local.json'),duration)
            if not candidates:
                raise Pending('Nenhum candidato de até 60 segundos dentro da edição principal. Use a skill shorts para definir outro trecho.')
            anchors={item['id']:item['start_anchor'] for item in selection['short_candidates']}
            cover_selection=f/'short-cover-times.local.json'
            cover_times=read_json(cover_selection) if cover_selection.is_file() else {}
            for i,segment in enumerate(candidates[:data.get('short_limit',1)],1):
                name=f'{data["name"]}-Short-{i:02d}'
                output=job.root/'shorts'/f'{name}.mp4'
                output.parent.mkdir(exist_ok=True)
                ass=f/f'short-{i:02d}.working.ass'
                phrase=anchors[segment['id']]
                title=short_title(phrase,title_fallback)
                if cfg.get('render_backend')=='resolve_mcp':
                    finalize_resolve_short(job,data,name,segment,phrase,output)
                else:
                    if not output.exists():
                        opening_card(ass,phrase)
                        render_short(f/'source.mp4',name,segment['start'],segment['end'],ass=ass.relative_to(job.root),output_dir=output.parent)
                    validate_short(output)
                mosaic=f/f'short-{i:02d}.working.jpg'
                _,_,length=probe(output)
                preview(output,[min(length-.05,length*t) for t in (.1,.35,.65,.9)],mosaic)
                thumbnail=job.root/'thumbnails'/f'{output.stem}-thumbnail.jpg'
                thumbnail.parent.mkdir(exist_ok=True)
                if not thumbnail.exists():
                    short_cover(output,thumbnail,length,title,(f/f'short-{i:02d}-cover.working.ass').relative_to(job.root),
                                frame_at=cover_times.get(str(i)))
                credits=read_json(f/'creditos.json')
                description='Sermon excerpt.'
                if credits.get('title'): description=f'Excerpt from {credits["title"]}.'
                if credits.get('preacher'): description+=f' Preacher: {credits["preacher"]}.'
                if credits.get('source'): description+=f' Full sermon: {credits["source"]}'
                made.append({'path':output.relative_to(job.root).as_posix(),'title':title,'duration':length,
                             'description':description,
                             'cover':thumbnail.relative_to(job.root).as_posix(),
                             'reframe':'central; revisão visual obrigatória','preview':str(mosaic)})
                if cfg.get('resolve_preflight') is False:
                    made[-1]['artifact_sha256']=digest(output)
        save_json(f/data.get('shorts_result_name','shorts-result.local.json'),made)
    elif stage=='qa':
        from validacao import audit
        direct=job.phase('resolve')/'direct.manifest.json'
        audit(f,job.movie(data),job.cover(data),data['name'],direct if direct.is_file() else None)
    elif stage=='review':
        qa=read_json(f/'validacao.local.json')
        short_results=read_json(f/'shorts-result.local.json')
        mosaics=[f/sample['image'] for sample in qa.get('review_samples',[])] or [f/'qa-mosaic.working.jpg']
        images=[*mosaics,job.cover(data),*[Path(s['preview']) for s in short_results],
                *[job.root/s['cover'] for s in short_results if s.get('cover')]]
        result=editorial(job,'review',{'qa':qa,'segments':read_json(f/'resolved.local.json'),'shorts':short_results},cfg,images)
        save_json(f/'review.local.json',result)
        if result['decision']=='targeted_revision':
            from revisao import revision_message
            raise Pending(revision_message(data,result))
        if result['decision']!='approved':
            raise Pending('Revisão requer avaliação humana.')
    elif stage=='publish':
        result={'status':'local','published':False}
        if data['publish']:
            if data.get('credits_deferred'):
                credits=read_json(f/'creditos.json')
                if any(not str(credits.get(k) or '').strip() for k in CREDIT_FIELDS):
                    raise Pending('Créditos pendentes para publicar. Informe os dados da pregação e retome.')
                from youtube import metadata
                metadata(f)
            review_path=f/'review.local.json'
            if not review_path.is_file() or read_json(review_path).get('decision')!='approved':
                raise Pending('Publicação exige aprovação editorial.')
            python=ROOT/'.local/youtube-env/Scripts/python.exe'
            if not python.is_file():
                raise Pending('Ambiente do YouTube ausente. Execute ./scr/youtube.ps1 instalar.')
            action='agendar-producao' if data.get('publish_short') else 'agendar'
            output=command(python,'-E','-s','-X','utf8','-B',ROOT/'scr/youtube.py',action,job.id,data['name'])
            if action=='agendar-producao':
                confirmed=re.search(r'^Produção agendada: (.+)$',output,re.MULTILINE)
                if not confirmed:
                    raise Pending('Agendamento da produção sem confirmação; consulte o registro do YouTube antes de retomar.')
                result={'status':'scheduled','published':True,'offer_short':False,**json.loads(confirmed[1])}
            else:
                urls=re.findall(r'https://youtu\.be/[A-Za-z0-9_-]+',output)
                confirmed=re.search(r'Agendamento confirmado: (.+? \(Brasília\))',output)
                if not urls or not confirmed:
                    raise Pending('Agendamento sem confirmação; consulte o registro do YouTube antes de retomar.')
                result={'status':'scheduled','published':True,'url':urls[-1],'scheduled':confirmed[1],
                        'offer_short':not ('shorts' in data['formats'])}
        save_json(f/'publication-result.local.json',result)
        from youtube import write_metadata_bundle
        write_metadata_bundle(f,job.root/'metadados'/data['name'])


def stop_process(proc):
    if proc.poll() is not None:
        return
    if os.name=='nt':
        subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True)
    else:
        os.killpg(proc.pid,signal.SIGTERM)
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill(); proc.wait()


def resolve_progress(job,stage,started):
    directory=job.phase('resolve' if stage=='render' else 'shorts')
    paths=list(directory.glob('*.progress.json'))
    if stage=='render': paths.append(job.folder/'progresso.local.json')
    reports=[]
    for path in paths:
        try:
            updated=path.stat().st_mtime
            if updated>=started:
                reports.append((updated,path))
        except OSError: pass
    if reports:
        _,path=max(reports)
        try:
            report=read_json(path)
            if str(report.get('render_status','')).casefold()=='rendering' and type(report.get('percent')) in (int,float):
                return path,report.get('project'),report['percent']
        except (OSError,ValueError): pass
    return None


def child(job,stage,timeout,attempt):
    log=job.control/f'{stage}-{attempt}.log'
    result_file=job.control/'stage-result.json'
    if result_file.exists(): result_file.unlink()
    args=[sys.executable,'-B',str(Path(__file__).resolve()),'--root',str(job.root),'_stage','--job',job.id,'--stage',stage]
    cfg=job.read()['config']
    watch_resolve=stage in ('render','shorts') and cfg.get('render_backend')=='resolve_mcp'
    idle_limit=cfg.get('render_stall_seconds',300)
    wall_start=time.time()
    with log.open('w',encoding='utf8') as output:
        proc=subprocess.Popen(args,cwd=job.root,stdout=output,stderr=subprocess.STDOUT,start_new_session=os.name!='nt')
        checked=changed=time.monotonic()
        deadline=checked+timeout
        last_progress=None
        try:
            while proc.poll() is None:
                if job.cancel.exists():
                    stop_process(proc)
                    if watch_resolve:
                        from resolve_worker import stop_owned
                        stop_owned(job)
                    return {'status':'canceled','error':'Cancelado pelo operador.'}
                now=time.monotonic()
                if watch_resolve and now-checked>=2:
                    progress=resolve_progress(job,stage,wall_start)
                    if progress!=last_progress:
                        last_progress=progress; changed=now
                    checked=now
                stalled=last_progress is not None and now-changed>=idle_limit
                if stalled or now>deadline:
                    stop_process(proc)
                    if watch_resolve:
                        from resolve_worker import stop_owned
                        stop_owned(job)
                    if stalled:
                        return {'status':'blocked','error':f'Percentual do Resolve sem avanço por {idle_limit}s.'}
                    return {'status':'retryable_error','error':'Tempo limite da etapa.'}
                time.sleep(.5)
        except BaseException:
            stop_process(proc); raise
    return read_json(result_file) if result_file.exists() else {'status':'failed','error':f'Etapa interrompida (código {proc.returncode}).'}


def status(job):
    data=job.read()
    result={'id':job.id,'name':data['name'],'status':data['status'],'next':next((s for s in STAGES if data['stages'].get(s,{}).get('status')!='done'),None),
            'stages':{s:{k:r[k] for k in ('status','elapsed','attempts','error','recovery') if k in r} for s,r in data['stages'].items()}}
    publication=job.folder/'publication-result.local.json'
    if data['status']=='scheduled' and publication.is_file():
        result['publication']=read_json(publication)
    return result


def start_background(job):
    """Launch the existing worker and return immediately."""
    data=job.read()
    if data['status'] in ('scheduled','ready_local'):
        return status(job)
    log=job.control/'background.log'
    with exclusive(job.root):
        pass
    with log.open('ab') as output:
        args=[sys.executable,'-B',str(Path(__file__).resolve()),'--root',str(job.root),'resume','--job',job.id]
        flags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0
        process=subprocess.Popen(args,cwd=job.root,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,
                                 creationflags=flags,start_new_session=os.name!='nt')
    return {'id':job.id,'status':'started_in_background','pid':process.pid,'log':str(log)}


CODEX_SPEND_CAP='Limite de gastos do workspace do Codex atingido.'


def editorial_events(job):
    return set(job.control.glob('*/*-[0-9]*.events.jsonl'))


def editorial_failure(job,error,previous_events):
    if 'Codex CLI não concluiu a decisão' not in error:
        return error
    # Only inspect editorial calls made during this attempt.
    for path in editorial_events(job)-previous_events:
        try:
            with path.open(encoding='utf-8-sig') as stream:
                for line in stream:
                    try:
                        event=json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if (isinstance(event,dict) and event.get('type')=='error'
                            and 'spend cap' in str(event.get('message','')).casefold()):
                        return (CODEX_SPEND_CAP+' Peça ao responsável pelo workspace para aumentar o limite. '
                                'Depois, clique em Retomar job.')
        except (OSError,UnicodeError):
            continue
    return error


def recover_stage(job,stage,data,record):
    from recovery import diagnose, preview_adjustment
    from revisao import revision_request

    error=record.get('error','')
    editorial_revision=revision_request(job,data) if stage in ('render','review') else None
    if (record['status'] not in ('failed','blocked','retryable_error') or job.cancel.exists()
            or error.startswith(('Preencha ','Créditos pendentes para publicar.',CODEX_SPEND_CAP))
            or (editorial_revision and editorial_revision[0]==stage)):
        return None
    preview=(not record.get('extra_preview') and preview_adjustment(job,stage,data,error))
    retry=(stage!='publish' and not error.startswith(('Percentual do Resolve','A prévia requer intervenção:')))
    actions=['operator']
    if preview: actions.append('extra_preview')
    elif retry: actions.append('retry')
    record['recovery']={'status':'running','started_at':stamp()}
    job.save(data)
    try:
        result=diagnose(job,stage,data,record,actions)
        record['recovery'].update(status='done',finished_at=stamp(),**result)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
        record['recovery'].update(status='failed',finished_at=stamp(),diagnosis=str(exc)[:300])
        result=None
    job.save(data)
    return result['action'] if result else None


def run(job,dry_run=False,resume=False):
    if dry_run:
        return {'dry_run':True,'job':status(job),'stages':STAGES,'publish':job.read()['publish']}
    from revisao import pending_targeted, prepare, revision_request, revision_message
    existing=job.read()
    if existing.get('revision_job'):
        return run(Job(job.root,existing['revision_job']),resume=True)
    # Resume an editorial correction without invalidating the previously rendered cut.
    if resume and pending_targeted(job,existing):
        return revise(job,prepare)
    with exclusive(job.root):
        data=job.read()
        if resume and data['status']=='blocked':
            request=revision_request(job,data)
            cached=job.phase('review')/'review.json'
            if (request and request[0]=='review' and not pending_targeted(job,data)
                    and cached.is_file() and read_json(cached)==request[1]):
                data['stages']['review']['error']=revision_message(data,request[1])
                job.save(data)
                return status(job)
        if data.get('file') and 'credits_deferred' not in data and data['stages'].get('source',{}).get('status')!='done':
            data['credits_deferred']=True
        if resume and job.cancel.exists(): job.cancel.unlink()
        if job.cancel.exists(): raise Pending('Job cancelado; use resume para continuar.')
        data['status']='running'; job.save(data)
        previous_changed=False
        for stage in STAGES:
            record=data['stages'].setdefault(stage,{})
            code=stage_version(stage,data)
            legacy_rendered=(stage=='render' and 'resolve_preflight' not in data['config']
                             and record.get('status')=='done')
            if record.get('status')=='done' and not previous_changed and (record.get('code')==code or legacy_rendered) and record.get('artifacts')==stage_outputs(stage,job,data):
                continue
            if stage=='render' and record.get('status')=='done' and job.movie(data).exists():
                record.update(status='blocked',error='Dependência da montagem mudou; use um novo job/nome para revisão.')
                data['status']='blocked'; job.save(data); break
            previous_artifacts=record.get('artifacts')
            attempts=data['config']['max_attempts']
            diagnosed=False
            for turn in range(attempts+1):
                if job.cancel.exists():
                    record.update(status='canceled',error='Cancelado pelo operador.'); break
                n=record.get('attempts',0)+1
                record.pop('error',None)
                record.update(status='running',attempts=n,started_at=stamp(),code=code); job.save(data)
                start=time.monotonic()
                try:
                    result=child(job,stage,data['config']['stage_timeout_seconds'],n)
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
                    result={'status':'failed','error':f'Falha ao supervisionar a etapa: {exc}'}
                record.update(result,elapsed=round(time.monotonic()-start,3),finished_at=stamp())
                if result['status']=='done':
                    artifacts=stage_outputs(stage,job,data)
                    if len(artifacts)<len(output_files(stage,job,data)):
                        record.update(status='failed',error='Artefatos esperados ausentes.')
                    else:
                        record['artifacts']=artifacts
                        record.pop('error',None)
                record.setdefault('history',[]).append({k:record[k] for k in ('attempts','status','elapsed','started_at','finished_at','error') if k in record})
                job.save(data)
                if record['status'] in ('done','canceled'):
                    break
                action=None
                if not diagnosed:
                    action=recover_stage(job,stage,data,record)
                    diagnosed=True
                if job.cancel.exists():
                    record.update(status='canceled',error='Cancelado pelo operador.'); job.save(data); break
                if action=='extra_preview':
                    record['extra_preview']=True
                    job.save(data)
                retry=record['status']=='retryable_error' and stage!='publish' and turn+1<attempts
                if action=='operator' or not (action in ('retry','extra_preview') or retry):
                    break
                time.sleep(2**turn)
            if record['status']!='done':
                data['status']=record['status']; job.save(data); break
            previous_changed=previous_changed or previous_artifacts!=record.get('artifacts')
        else:
            data['status']='scheduled' if data['publish'] else 'ready_local'; job.save(data)
        editorial_metrics=[dict(phase=p.parent.name,**read_json(p)) for p in job.control.glob('*/*.metrics.json')]
        known=[e for e in editorial_metrics if e.get('usage_events')]
        totals={k:sum(e.get(k,0) for e in known) for k in ('input_tokens','cached_input_tokens','input_new','output_tokens','gross','auxiliary')}
        metrics={'job':job.id,'stages':{s:{'seconds':sum(h['elapsed'] for h in r.get('history',[])),'attempts':r.get('attempts',0)} for s,r in data['stages'].items()},
                 'editorial':editorial_metrics,'totals':totals if known else None,'cli_invocations':len(editorial_metrics),
                 'model_responses':None,'cost':None}
        save_json(job.control/'metrics.json',metrics)
    if pending_targeted(job,job.read()) and not job.cancel.exists():
        return revise(job,prepare)
    return status(job)


def revise(job,prepare):
    from revisao import revision_request
    with exclusive(job.root):
        data=job.read()
        if job.cancel.exists(): return status(job)
        request=revision_request(job,data)
        if request is None: return status(job)
        review=data['stages'][request[0]]
        data['status']='running'; review['status']='running'; review['started_at']=stamp(); job.save(data)
        previous_events=editorial_events(job)
        try:
            child=prepare(job,data)
        except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
            error=editorial_failure(job,str(exc),previous_events)
            data['status']='blocked'; review.update(status='blocked',error=f'Correção editorial pendente: {error}'); job.save(data)
            return status(job)
        data['status']='blocked'; review.update(status='blocked',error=f'Nova versão criada: {child.id}'); job.save(data)
        if job.cancel.exists():
            child.cancel.touch(); return status(job)
    return run(child,resume=True)


def stage_version(stage,data=None):
    modules={'source':['fonte.py','fonte_browser.py'],'transcript':['editor.py'],'selection':['alinhamento.py','etapa_ia.py'],
             'direction':['catalogo.py','etapa_ia.py'],'metadata':['youtube.py','etapa_ia.py'],
             'plan':['alinhamento.py','montagem_canal.py'],'render':['montagem_canal.py','graficos.py','movimento.py'],
             'thumbnail':['render-thumbnail.ps1','pipeline-thumbnail.ps1'],'shorts':['shorts.py'],
             'qa':['validacao.py','editor.py'],'review':['etapa_ia.py'],'publish':['youtube.py']}
    files=[ROOT/'scr'/name for name in modules[stage]]
    if stage in ('render','shorts') and data and data['config'].get('render_backend')=='resolve_mcp':
        files.extend(ROOT/'scr'/name for name in ('resolve_native.py','resolve_worker.py'))
        if data['config'].get('resolve_editorial'):
            files.extend(ROOT/'scr'/name for name in ('resolve_edit.py','etapa_ia.py'))
            files.extend(ROOT/'config/schemas'/f'{phase}.json' for phase in ('timeline','timeline_review'))
    schema=ROOT/'config/schemas'/f'{stage}.json'
    if schema.exists(): files.append(schema)
    if stage=='direction': files.append(ROOT/'config/schemas/creative.json')
    return hashlib.sha256(b''.join(file.read_bytes() for file in files)).hexdigest()[:16]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT,help=argparse.SUPPRESS)
    sub=p.add_subparsers(dest='action',required=True)
    queue=sub.add_parser('enqueue'); queue.add_argument('--job',required=True); queue.add_argument('--name',required=True)
    source=queue.add_mutually_exclusive_group(required=True); source.add_argument('--url'); source.add_argument('--from-id'); source.add_argument('--file',type=Path)
    queue.add_argument('--credits',type=Path)
    queue.add_argument('--rights-evidence',help=argparse.SUPPRESS)
    queue.add_argument('--reuse-name'); queue.add_argument('--config',type=Path); queue.add_argument('--formats',default='long,shorts')
    queue.add_argument('--editorial-mode',choices=('manual','codex'))
    policy=queue.add_mutually_exclusive_group(); policy.add_argument('--publish',action='store_true'); policy.add_argument('--no-publish',action='store_true')
    queue.add_argument('--dry-run',action='store_true')
    for action in ('run','resume','start','status','cancel','validate','derive-short'):
        q=sub.add_parser(action); q.add_argument('--job',required=True)
        if action in ('run','resume'): q.add_argument('--dry-run',action='store_true')
    worker=sub.add_parser('worker'); worker.add_argument('--max-workers',type=int,default=1); worker.add_argument('--dry-run',action='store_true')
    internal=sub.add_parser('_stage',help=argparse.SUPPRESS); internal.add_argument('--job',required=True); internal.add_argument('--stage',choices=STAGES,required=True)
    add=sub.add_parser('asset-add'); add.add_argument('file',type=Path)
    for name in ('title','author','source-url','evidence-url','license','tags'): add.add_argument('--'+name,required=True)
    add.add_argument('--attribution',default=''); add.add_argument('--restrictions',default=''); add.add_argument('--approved',action='store_true')
    find=sub.add_parser('asset-search'); find.add_argument('theme')
    args=p.parse_args(); root=args.root.resolve(); os.chdir(root)
    if args.action=='enqueue':
        settings=config(args.config)
        if args.editorial_mode: settings['editorial_mode']=args.editorial_mode
        out=enqueue(root,args.job,args.name,args.url,args.from_id,args.reuse_name,settings,tuple(args.formats.split(',')),args.publish,args.dry_run,args.file,args.credits)
    elif args.action=='worker':
        if args.max_workers!=1: raise ValueError('Uma GPU: worker local sequencial.')
        out=[]
        for path in sorted((root/'.local/pipeline/jobs').glob('*/state.json')):
            job=Job(root,path.parent.name)
            if job.read()['status'] in ('queued','running','retryable_error'):
                out.append(run(job,args.dry_run))
    elif args.action=='asset-add':
        out={'asset_id':register(root,args.file,title=args.title,author=args.author,source_url=args.source_url,evidence_url=args.evidence_url,
                                 license=args.license,attribution=args.attribution,restrictions=args.restrictions,tags=args.tags,approved=args.approved)}
    elif args.action=='asset-search': out=search(root,args.theme)
    else:
        job=Job(root,args.job)
        if args.action in ('run','resume'): out=run(job,args.dry_run,args.action=='resume')
        elif args.action=='start': out=start_background(job)
        elif args.action=='status': out=status(job)
        elif args.action=='cancel': job.read(); job.cancel.touch(); out={'status':'cancel_requested'}
        elif args.action=='validate':
            with exclusive(root): run_stage(job,'qa',job.read())
            out=read_json(job.folder/'validacao.local.json')
        elif args.action=='derive-short':
            with exclusive(root):
                data=job.read()
                if data['status'] not in ('scheduled','ready_local'):
                    raise Pending('Conclua a edição principal antes de criar um Short.')
                data=dict(data,formats=['long','shorts'],short_limit=1,shorts_result_name='shorts-after.local.json')
                run_stage(job,'shorts',data)
            out=read_json(job.folder/'shorts-after.local.json')
        else:
            previous_events=editorial_events(job)
            try:
                run_stage(job,args.stage,job.read()); out={'status':'done'}
            except Pending as exc: out={'status':'blocked','error':editorial_failure(job,str(exc),previous_events)}
            except EditorialTimeout as exc: out={'status':'retryable_error','error':str(exc)}
            except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
                message=str(exc)
                transient=args.stage=='source' and bool(re.search(r'curl (?:5|6|7|18|28|35|52|55|56):',message))
                out={'status':'retryable_error' if transient else 'blocked','error':message[-600:]}
            save_json(job.control/'stage-result.json',out)
    print(json.dumps(out,ensure_ascii=False,indent=2))


if __name__=='__main__':
    try: main()
    except (ValueError,OSError,RuntimeError) as exc: sys.exit(str(exc))
