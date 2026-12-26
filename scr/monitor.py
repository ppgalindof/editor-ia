"""Resumo da fila para a interface, a partir dos checkpoints e métricas locais."""
from datetime import datetime
import json


STAGES=('source','transcript','selection','direction','metadata','plan','render','thumbnail','shorts','qa','review','publish')
LABELS=dict(source='Fonte e créditos',transcript='Transcrição',selection='Seleção editorial',direction='Direção artística',metadata='Metadados',plan='Plano',render='Renderização',thumbnail='Thumbnail',shorts='Shorts',qa='Validação técnica',review='Revisão editorial',publish='Entrega e publicação')
STATES=dict(queued='Na fila',running='Executando',blocked='Pendência',ready_local='Concluído localmente',scheduled='Agendado',canceled='Cancelado',retryable_error='Falha temporária',failed='Falha')
ACTIVITIES=dict(source='Importando e validando a gravação',transcript='Transcrevendo o áudio com Whisper local',
                selection='Preparando e alinhando a seleção editorial',direction='Consultando o acervo e preparando referências visuais',
                metadata='Preparando e validando os metadados',plan='Compilando o plano e sincronizando as falas',
                render='Montando e renderizando o vídeo com FFmpeg',thumbnail='Gerando a capa',
                shorts='Verificando e processando Shorts solicitados',qa='Verificando vídeo, áudio e prévias',
                review='Preparando a revisão editorial',publish='Conferindo a entrega e o agendamento')
PHASES=dict(selection='selection',direction='direction',creative='direction',metadata='metadata',resolve='render',shorts='shorts',review='review',revision='review')
PHASE_LABELS={phase:LABELS[stage] for phase,stage in PHASES.items()}
PHASE_LABELS['creative']='Direção artística e metadados'
PHASE_LABELS['resolve']='Montagem e render no DaVinci via MCP'
PHASE_LABELS['revision']='Correção editorial localizada'
PHASE_LABELS['shorts']='Montagem de Short no DaVinci via MCP'
PHASE_LABELS['timeline']='Decisões de montagem e Fusion'
PHASE_LABELS['timeline-review']='Revisão da prévia antes do render final'


def number(value):
    return f'{value:,}'.replace(',','.')


def timestamp(value):
    if not value: return 0
    return datetime.fromisoformat(value).timestamp()


def elapsed(seconds):
    seconds=max(0,round(seconds))
    minutes,seconds=divmod(seconds,60)
    return f'{minutes}min {seconds:02d}s' if minutes else f'{seconds}s'


def brief_error(error):
    if not error: return ''
    line=next((line.strip() for line in str(error).splitlines() if line.strip()),'')
    return line if len(line)<=180 else line[:177]+'...'


def file_created(path):
    stat=path.stat()
    return getattr(stat,'st_birthtime',stat.st_ctime)


def production_progress(control,state,media):
    stages=state.get('stages',{})
    done=sum(stages.get(stage,{}).get('status')=='done' for stage in STAGES)
    stage=next((stage for stage in STAGES if stages.get(stage,{}).get('status')=='running'),None)
    if stage is None:
        stage=next((stage for stage in STAGES if stages.get(stage,{}).get('status')!='done'),None)
    record=stages.get(stage,{})
    fraction=0
    if state.get('status')=='running' and record.get('status')=='running':
        progress=None
        if stage=='render':
            progress=media/'progresso.local.json'
        elif stage=='shorts' and state.get('name'):
            progress=control/'shorts'/f'{state["name"]}-Short-01.progress.json'
        if progress is not None:
            try:
                if progress.stat().st_mtime>=timestamp(record.get('started_at')):
                    report=json.loads(progress.read_text(encoding='utf8'))
                    render_status=str(report.get('render_status','')).casefold()
                    if report.get('status')=='validado' or render_status in ('complete','completed'):
                        fraction=1
                    elif render_status=='rendering' and type(report.get('percent')) in (int,float):
                        fraction=min(1,max(0,report['percent']/100))
            except (OSError,ValueError): pass
    percent=min(99,int(100*(done+fraction)/len(STAGES))) if done<len(STAGES) else 100
    return stage,done,percent


def snapshot(control,state,short_started=None,media=None):
    """Reconstruct the stage/CLI history without reading prompts or model output."""
    entries=[]
    stages=state.get('stages',{})
    active_stage=next((stage for stage in STAGES if stages.get(stage,{}).get('status')=='running'),None)
    diagnosing=next((stage for stage in STAGES if stages.get(stage,{}).get('recovery',{}).get('status')=='running'),None)
    active_start=timestamp(stages.get(active_stage,{}).get('started_at'))
    running=state.get('status')=='running'
    if short_started is not None:
        active_stage='shorts'; active_start=short_started; running=True
    activities=dict(ACTIVITIES)
    if state.get('config',{}).get('render_backend')=='resolve_mcp':
        activities['render']='Preparando ou acompanhando a montagem, prévia e render no Resolve Studio'
    if state.get('created_at'):
        entries.append((timestamp(state['created_at']),'Python local','Produção registrada na fila.'))
    for stage in STAGES:
        record=stages.get(stage,{})
        recovery=record.get('recovery',{})
        if recovery.get('started_at'):
            entries.append((timestamp(recovery['started_at']),'Codex',f'{LABELS[stage]}: diagnóstico de recuperação iniciado.'))
        if recovery.get('finished_at'):
            entries.append((timestamp(recovery['finished_at']),'Codex',f'{LABELS[stage]}: {recovery["diagnosis"]}'))
        attempts=list(record.get('history',[]))
        if record.get('started_at') and not any(a.get('attempts')==record.get('attempts') for a in attempts):
            attempts.append(record)
        for attempt in attempts:
            started=timestamp(attempt.get('started_at'))
            if not started: continue
            entries.append((started,'Python local',f'{activities[stage]} (tentativa {attempt.get("attempts",1)}).'))
            finished=timestamp(attempt.get('finished_at'))
            if not finished or attempt.get('status')=='running': continue
            status=attempt.get('status')
            outcome='Concluída' if status=='done' else STATES.get(status,status)
            message=f'{LABELS[stage]} — {outcome} ({elapsed(attempt.get("elapsed",finished-started))}).'
            error=attempt.get('error') or (record.get('error') if attempt.get('attempts')==record.get('attempts') else None)
            if status!='done' and error:
                message+=f' {brief_error(error)}'
            entries.append((finished,'Python local',message))

    active_phases=[]
    known=unknown=0
    totals={'input_new':0,'cached_input_tokens':0,'output_tokens':0}
    directories=[(control/phase,phase,stage) for phase,stage in PHASES.items()]
    for directory in control.glob('*-repair'):
        phase=directory.name.removesuffix('-repair')
        if directory.is_dir() and phase in PHASES:
            directories.append((directory,phase,PHASES[phase]))
    for directory in control.glob('*timeline*'):
        if directory.is_dir():
            phase='timeline-review' if 'timeline-review' in directory.name else 'timeline'
            stage='shorts' if directory.name.startswith('short-') else 'render'
            directories.append((directory,phase,stage))
    for directory in control.glob('recovery-*'):
        stage=directory.name.split('-')[1]
        if stage in STAGES: directories.append((directory,'recovery',stage))
    for directory,phase,stage in directories:
        for events in directory.glob('*.events.jsonl'):
            metrics=events.with_name(events.name.replace('.events.jsonl','.metrics.json'))
            try:
                started=file_created(events)
                usage=json.loads(metrics.read_text(encoding='utf-8-sig')) if metrics.exists() else None
            except (OSError,ValueError):
                continue
            label=PHASE_LABELS.get(phase,'Diagnóstico de recuperação')
            entries.append((started,'Codex',f'{label}: chamada editorial iniciada.'))
            if usage is None:
                if running and (active_stage==stage or (phase=='revision' and active_stage=='render')) and started>=active_start-1:
                    active_phases.append(phase)
                else:
                    unknown+=1
                continue
            finished=metrics.stat().st_mtime
            if usage.get('usage_events'):
                known+=1
                for key in totals: totals[key]+=usage.get(key,0)
                message=(f'{label}: {number(usage.get("input_new",0))} entrada nova, '
                         f'{number(usage.get("cached_input_tokens",0))} em cache e '
                         f'{number(usage.get("output_tokens",0))} saída.')
            else:
                unknown+=1
                message=f'{label}: finalizada, tokens não informados pela CLI.'
            entries.append((finished,'Codex',message))

    if diagnosing and running:
        activity=f'Codex — Diagnosticando a etapa de {LABELS[diagnosing]} (tokens em apuração)'
    elif active_phases:
        activity=f'Codex — {PHASE_LABELS[active_phases[-1]]} (tokens em apuração)'
    elif running:
        activity=f'Python local — {activities.get(active_stage,"Coordenando a fila")} (sem tokens do Codex)'
        if active_stage in ('render','shorts'):
            if media is not None and active_stage=='render' and state.get('config',{}).get('render_backend')=='resolve_mcp':
                try:
                    if any(path.stat().st_mtime>=active_start for path in media.glob('source-resolve-*.working.mp4')):
                        activity='Python local — Adaptando a gravação para o DaVinci Resolve com FFmpeg'
                except OSError: pass
            directory=control/('resolve' if active_stage=='render' else 'shorts')
            startup=directory/'startup.local.json'
            try:
                if startup.stat().st_mtime>=active_start:
                    progress=json.loads(startup.read_text(encoding='utf8'))
                    if progress.get('status')=='starting':
                        activity=f'Python local — Aguardando inicialização do DaVinci Resolve ({elapsed(progress["elapsed_seconds"])} de {elapsed(progress["timeout_seconds"])})'
            except (OSError,ValueError,KeyError): pass
            paths=list(directory.glob('*.progress.json'))
            if media is not None and active_stage=='render':
                paths.append(media/'progresso.local.json')
            try:
                recent=[(path.stat().st_mtime,path) for path in paths if path.is_file()]
                if recent:
                    updated,path=max(recent)
                    progress=json.loads(path.read_text(encoding='utf8'))
                    if updated>=active_start and str(progress.get('render_status','')).casefold()=='rendering' and isinstance(progress.get('percent'),(int,float)):
                        activity=f'Python local — Renderizando no DaVinci Resolve ({progress["percent"]:.0f}%; {elapsed(datetime.now().timestamp()-active_start)} na etapa)'
            except (OSError,ValueError,KeyError): pass
    else:
        activity='Aguardando operador' if state.get('status')=='blocked' else 'Nenhuma etapa em execução'
    tokens=totals['input_new']+totals['output_tokens']
    summary=(f'Codex: {number(tokens)} tokens (entrada nova + saída) · '
             f'{number(totals["cached_input_tokens"])} em cache · {known} chamada(s) com uso registrado')
    if active_phases: summary+=f' · {len(active_phases)} em andamento'
    if unknown: summary+=f' · {unknown} sem uso informado'
    if state.get('prior_auxiliary_tokens'): summary+=f' · {number(state["prior_auxiliary_tokens"])} tokens da versão anterior'
    return sorted(entries),activity,summary
