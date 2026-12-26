"""Offline queue, editorial contracts, catalog and optional full local fixture."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from contextlib import chdir

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scr'))
from alinhamento import words,locate,compact,resolve_selection,compile_plan
from ambiente import production_environment, powershell
from catalogo import register,search,approved_path
from editor import command
from etapa_ia import validate_schema,read_json,usage_from_events,SCHEMAS
from pipeline import Job,config,enqueue,run,STAGES,run_stage,exclusive,stage_outputs,editorial_failure
from fonte import extract, ingest, save_json


class PipelineTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.root=Path(tmp.name)

    def test_export_validation_survives_rename_and_checks_for_changes(self):
        from validacao import validated_export

        staging=self.root/'test.working.mp4'
        exported=self.root/'test.mp4'
        timeline=self.root/'timeline.json'
        checkpoint=self.root/'render-validation.local.json'
        staging.write_bytes(b'original')
        save_json(timeline,{'cuts':[{'frames':10}]})
        with patch('validacao.validate',return_value={'duration_seconds':1}) as validate:
            original=validated_export(staging,timeline,checkpoint)
            staging.replace(exported)
            self.assertEqual(validated_export(exported,timeline,checkpoint),original)
            validate.assert_called_once()
            exported.write_bytes(b'changed')
            updated=validated_export(exported,timeline,checkpoint)
            self.assertNotEqual(updated['artifact_sha256'],original['artifact_sha256'])
            self.assertEqual(validate.call_count,2)

    def test_automatic_revision_has_a_separate_budget_shared_with_its_new_version(self):
        from etapa_ia import Pending
        from pipeline import editorial, editorial_budget, revision_preparation_tokens

        settings=dict(config(),editorial_mode='codex',max_auxiliary_tokens=100,max_revision_auxiliary_tokens=60)
        original=Job(self.root,'original')
        revised=Job(self.root,'revised')
        original.phase('review').mkdir(parents=True)
        original.phase('revision').mkdir()
        original.phase('revision-repair').mkdir()
        revised.phase('timeline').mkdir(parents=True)
        revised.phase('review').mkdir()
        original.save({'config':settings})
        save_json(original.phase('review')/'review-01.metrics.json',{'auxiliary':105})

        with self.assertRaisesRegex(Pending,'Orçamento editorial auxiliar'):
            editorial_budget(original,settings)
        with patch('pipeline.decide') as decide:
            editorial(original,'revision',{},settings)
            decide.assert_called_once()

        save_json(original.phase('revision')/'revision-01.metrics.json',{'auxiliary':30})
        editorial_budget(original,settings,preparing_revision=True)
        save_json(original.phase('revision-repair')/'revision-01.metrics.json',{'auxiliary':10})
        revised.save({'config':settings,'revision_parent':original.id,
                      'revision_preparation_tokens':revision_preparation_tokens(original)})
        save_json(revised.phase('timeline')/'timeline-01.metrics.json',{'auxiliary':19})
        editorial_budget(revised,settings)
        save_json(revised.phase('review')/'review-01.metrics.json',{'auxiliary':1})
        with self.assertRaisesRegex(Pending,'Orçamento da versão corrigida'):
            editorial_budget(revised,settings)
        unlimited=config()
        self.assertEqual((unlimited['max_auxiliary_tokens'],unlimited['max_revision_auxiliary_tokens']),(0,0))
        editorial_budget(original,unlimited)
        editorial_budget(original,unlimited,preparing_revision=True)
        editorial_budget(revised,unlimited)

    def test_resolve_short_keeps_only_the_final_export_in_the_shorts_folder(self):
        from pipeline import finalize_resolve_short

        job=Job(self.root,'test')
        name='Sermon-Short-01'
        output=self.root/'shorts'/f'{name}.mp4'
        output.parent.mkdir()
        work=job.phase('shorts')
        work.mkdir(parents=True)
        legacy_raw=output.with_suffix('.working.mp4')
        archived_raw=work/legacy_raw.name

        def render(job,data,name,segment,phrase,target):
            target.with_suffix('.working.mp4').write_bytes(b'raw')
            target.write_bytes(b'final')

        with patch('resolve_worker.build_short',side_effect=render) as build,patch('shorts.validate_short'):
            finalize_resolve_short(job,{},name,{},'Faith',output)
            self.assertEqual(build.call_args.args[-1],work/output.name)
            self.assertEqual(list(output.parent.iterdir()),[output])
            self.assertEqual(archived_raw.read_bytes(),b'raw')

            archived_raw.replace(legacy_raw)
            save_json(work/f'{name}.receipt.json',{'output':str(legacy_raw)})
            finalize_resolve_short(job,{},name,{},'Faith',output)
            build.assert_called_once()
            self.assertEqual(list(output.parent.iterdir()),[output])
            self.assertEqual(archived_raw.read_bytes(),b'raw')

            output.unlink()
            finalize_resolve_short(job,{},name,{},'Faith',output)
            self.assertEqual(build.call_args.args[-1],output)
            self.assertEqual(list(output.parent.iterdir()),[output])
            self.assertEqual(archived_raw.read_bytes(),b'raw')

    def test_compiler_serializes_overlapping_cards(self):
        rows=[[[1,2,' Alpha'],[3,4,' Beta'],[6,7,' Gamma'],[8,9,' Later'],[10,11,' Delta']]]
        segments=[dict(id='one',start=0,end=12,title='Reading')]
        first=dict(segment_id='one',start_anchor='Alpha',end_anchor='Later',style='verso',asset_id='',
                   label='Verse 1',size=60,lines=[dict(anchor='Alpha',text='Alpha',highlight=False),
                                                  dict(anchor='Beta',text='Beta',highlight=True)])
        second=dict(segment_id='one',start_anchor='Gamma',end_anchor='Delta',style='verso',asset_id='',
                    label='Verse 2',size=60,lines=[dict(anchor='Gamma',text='Gamma',highlight=False)])
        compile_plan(self.root,rows,segments,{'scenes':[first,second]},lambda _:None,12,30)
        from montagem_canal import parse
        _,cards,_=parse(self.root,12)
        self.assertEqual(cards[0][0][1],cards[0][1][0])
        self.assertEqual(cards[0][0][3][-1][0],3)
        from resolve_edit import select_frames
        layout={'rate':'30','cuts':[{'in_frame':0,'timeline_frame':0,'frames':360,
                                   'plates':[],'cards':[{'start':20,'end':170,'rows':[{'frame':90}]},
                                                        {'start':170,'end':330,'rows':[{'frame':180}]}]}]}
        self.assertTrue({round(158/30,3),round(182/30,3)}<=set(select_frames(layout)))
        first['lines'][-1]['anchor']='Later'
        with self.assertRaisesRegex(ValueError,'Tempo insuficiente'):
            compile_plan(self.root,rows,segments,{'scenes':[first,second]},lambda _:None,12,30)

    def test_short_candidates_must_fit_inside_one_cut_and_duration(self):
        from pipeline import short_candidates
        rows=[[[1,2,' Alpha'],[25,26,' Beta'],[50,51,' Gamma'],[70,71,' Delta']]]
        def entry(id,first,last):
            return dict(id=id,first_block='b000',last_block='b001',start_anchor=first,end_anchor=last,purpose='Clip')
        selection={'short_candidates':[entry('valid','Alpha','Beta'),entry('long','Alpha','Delta'),entry('outside','Gamma','Delta')]}
        self.assertEqual([s['id'] for s in short_candidates(rows,selection,[dict(start=0,end=60)],80)],['valid'])

    def test_selection_duration_is_repaired_before_render(self):
        from pipeline import editorial_selection
        job=Job(self.root,'test')
        data={'config':dict(config(),editorial_mode='codex'),'formats':['long']}
        invalid={'segments':['long']}; corrected={'segments':['shorter']}
        with patch('pipeline.editorial',return_value=invalid),patch('pipeline.resolve_selection',side_effect=[[dict(start=0,end=780)],[dict(start=0,end=590)]]),\
             patch('pipeline.editorial_budget'),patch('pipeline.decide',return_value=corrected) as decide:
            result,segments=editorial_selection(job,data,[],1000,{'blocks':[]})
        self.assertEqual(result,corrected)
        self.assertEqual(segments,[dict(start=0,end=590)])
        self.assertIn('780.0s',decide.call_args.args[2]['validation_error'])

    def test_thumbnail_frame_is_scoped_to_its_own_job(self):
        from pipeline import thumbnail_path
        first=Job(self.root,'a'); second=Job(self.root,'b')
        first.folder.mkdir(parents=True); second.folder.mkdir(parents=True)
        def extract(*args):
            Path(args[-1]).write_bytes(b'frame')
        with patch('pipeline.probe',return_value=({}, {}, 100)),patch('pipeline.command',side_effect=extract),\
             patch('pipeline.approved_path') as catalog:
            a=thumbnail_path(first,'source-frame-10000')
            b=thumbnail_path(second,'source-frame-10000')
        self.assertNotEqual(a,b)
        self.assertTrue(a.is_file() and b.is_file())
        catalog.assert_not_called()

    def test_anchors_and_compiler(self):
        rows=[[[1,1.3,' God'],[1.3,1.6,' calls'],[1.6,1.9,' every'],[1.9,2.1,' sinner'],[2.1,2.4,' to'],[2.4,2.8,' repentance.']]]
        self.assertEqual(compact(rows)[0]['id'],'b000')
        self.assertEqual(locate(words(rows),'God calls',0,3)[:2],(1,1.6))
        self.assertGreater(locate(words(rows),'God calls every to repentance',0,3)[2],.9)
        with self.assertRaises(ValueError): locate(words(rows*2),'God calls',0,3)
        entry=dict(id='one',first_block='b000',last_block='b000',start_anchor='God calls',end_anchor='to repentance',purpose='Call',theme='repentance')
        selection={'schema_version':'1.0','segments':[entry],'short_candidates':[]}
        validate_schema(selection,read_json(SCHEMAS/'selection.json'))
        segments=resolve_selection(rows,selection,5)
        source=self.root/'asset.jpg'; source.touch()
        folder=self.root/'midia'; folder.mkdir()
        direction={'scenes':[dict(segment_id='one',start_anchor='God calls',end_anchor='to repentance',style='imagem',asset_id='asset-id',label='REPENTANCE',size=60,
                                    lines=[dict(anchor='God calls',text='God calls',highlight=False),dict(anchor='to repentance',text='to repentance.',highlight=True)])]}
        compile_plan(folder,rows,segments,direction,lambda _:source,5,30)
        self.assertIn('+imagem',(folder/'plano.txt').read_text())
        with self.assertRaises(ValueError): validate_schema({'segments':[]},read_json(SCHEMAS/'selection.json'))

    def test_card_anchor_can_use_following_words_without_extending_scene(self):
        tokens=['Looking','for','Jesus','Christ','this','is','the','second','Jesus','Christ','this','is','the','second']
        rows=[[[i,i+.25,' '+word] for i,word in enumerate(tokens)]]
        segments=[{'id':'one','start':0,'end':14,'title':'Hope'}]
        direction={'scenes':[dict(segment_id='one',start_anchor='Looking for',end_anchor='for Jesus Christ',style='verso',asset_id='',label='TITUS 2:13',size=60,
                                    lines=[dict(anchor='Looking for',text='Looking for',highlight=False),
                                           dict(anchor='Jesus Christ this is the second',text='Jesus Christ.',highlight=True)])]}
        result=compile_plan(self.root,rows,segments,direction,lambda _:None,14,30)
        self.assertIn('+verso 0.000 3.700 60',result.read_text())
        self.assertIn('2.000 *Jesus Christ.',result.read_text())
        with self.assertRaises(ValueError): locate(words(rows),'this is the second',0,14,start_before=3.7)

    def test_catalog_rights_and_duplicates(self):
        path=self.root/'painting.jpg'; path.write_bytes(b'painting')
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        kwargs=dict(title='Repentance',author='Artist',source_url='https://example.org/art',evidence_url='https://example.org/license',license='Public domain',tags='repentance, grace')
        with patch('catalogo.fingerprint',return_value={'sha256':sha,'dhash':2}),patch('catalogo.command',return_value='{"streams":[{"width":900,"height":1200}]}'):
            asset=register(self.root,path,**kwargs)
            self.assertEqual(search(self.root,'repentance'),[])
            self.assertEqual(register(self.root,path,**kwargs,approved=True),asset)
            self.assertEqual(len(search(self.root,'repentance')),1)
            self.assertEqual(approved_path(self.root,asset,'job'),path)
            self.assertEqual(search(self.root,'grace')[0]['uses'],1)
            with self.assertRaises(ValueError): register(self.root,path,**dict(kwargs,license='CC BY-NC'),approved=True)

    def test_usage_deltas(self):
        path=self.root/'events.jsonl'
        path.write_text('\n'.join(json.dumps(x) for x in [{'type':'item.completed'}, {'type':'turn.completed','usage':{'input_tokens':100,'cached_input_tokens':70,'output_tokens':20}}]))
        use=usage_from_events(path)
        self.assertEqual((use['gross'],use['auxiliary'],use['model_responses']),(120,50,None))

    @unittest.skipUnless(os.name=='nt','Ambiente de produção Windows')
    def test_desktop_environment_without_pwsh_on_path(self):
        base=self.root/'transcritor'
        python=base/'.local/Python313/python.exe'
        python.parent.mkdir(parents=True); python.touch()
        system=Path(os.environ['SystemRoot'])
        with patch.dict(os.environ,{'PATH':str(system/'System32'),'EDITOR_PYTHON':''}):
            resolved,env=production_environment(self.root/'editor-ia')
            self.assertEqual(Path(resolved),python)
            self.assertIn(str(base/'.venv/Lib/site-packages'),env['PYTHONPATH'])
            self.assertEqual(Path(powershell()).name.lower(),'powershell.exe')

    def test_link_download_with_browser_fallback(self):
        url='https://www.sermonaudio.com/sermons/12345'
        link='https://cloud.sermonaudio.com/media/video/high/12345.mp4?download=true'
        html=f'<h1>Example Sermon</h1><a href="/speakers/42">Speaker</a><a href="/broadcasters/church">Church</a><tr><td>Recorded</td><td>May 5, 2013</td></tr><a href="{link}">Download 720p Video</a>'
        fields,selected=extract(html,url)
        self.assertEqual(selected,link)
        self.assertEqual(fields['preached'],'May 5, 2013')
        with patch('fonte.curl',side_effect=ValueError('curl 22: HTTP 403')), \
             patch('fonte_browser.browser_metadata',return_value=(fields,link)) as browser, \
             patch('fonte.download') as download:
            ingest(self.root,url)
            browser.assert_called_once_with(url,extract)
            download.assert_called_once_with(self.root,link)
        self.assertEqual(read_json(self.root/'creditos.json'),dict(fields,source=url))

    def test_queue_duplicate_resume_and_no_publish(self):
        enqueue(self.root,'job','Job',from_id='old')
        job=Job(self.root,'job')
        with self.assertRaises(ValueError): enqueue(self.root,'other','Job',from_id='old')
        executed=[]
        blocked=True
        def child(j,stage,timeout,attempt):
            executed.append(stage)
            if blocked and stage=='review': return {'status':'blocked','error':'human review'}
            return {'status':'done'}
        with patch('pipeline.child',side_effect=child),patch('pipeline.stage_outputs',return_value={'asset':'hash'}), \
             patch('pipeline.output_files',return_value=[Path('asset')]), \
             patch('recovery.diagnose',return_value={'action':'operator','diagnosis':'Aguardando avaliação humana.'}):
            self.assertEqual(run(job)['status'],'blocked')
            blocked=False; executed.clear()
            self.assertEqual(run(job,resume=True)['status'],'ready_local')
            self.assertEqual(executed,['review','publish'])
        self.assertFalse(job.read()['publish'])
        self.assertEqual(run(job,dry_run=True)['dry_run'],True)

    def test_codex_recovery_can_apply_one_more_preview_and_keeps_publication_gated(self):
        from resolve_native import COMPOSITION_REVISION

        enqueue(self.root,'job','Job',from_id='old',publish=True,settings=dict(config(),max_auto_revisions=1))
        job=Job(self.root,'job')
        review=job.phase(f'timeline-review-{COMPOSITION_REVISION}-02')
        review.mkdir()
        save_json(review/'timeline_review.json',{'decision':'adjust'})

        def child(current,stage,timeout,attempt):
            if stage=='render' and attempt==1:
                return {'status':'blocked','error':'A prévia requer intervenção: corrigir contraste.'}
            if stage=='render':
                self.assertTrue(current.read()['stages']['render']['extra_preview'])
            if stage=='publish':
                return {'status':'blocked','error':'Upload anterior sem ID confirmado.'}
            return {'status':'done'}

        with patch('pipeline.child',side_effect=child),patch('pipeline.stage_outputs',return_value={'asset':'hash'}), \
             patch('pipeline.output_files',return_value=[Path('asset')]),patch('pipeline.time.sleep'), \
             patch('recovery.diagnose',side_effect=[{'action':'extra_preview','diagnosis':'Corrigir a prévia.'},
                                                    {'action':'operator','diagnosis':'Conferir o Studio.'}]) as diagnose:
            outcome=run(job)
        self.assertEqual(outcome['next'],'publish')
        self.assertEqual(outcome['stages']['render']['attempts'],2)
        self.assertEqual(outcome['stages']['publish']['attempts'],1)
        self.assertEqual([call.args[-1] for call in diagnose.call_args_list],[['operator','extra_preview'],['operator']])

    def test_codex_spend_cap_blocks_without_calling_codex_for_recovery(self):
        enqueue(self.root,'job','Job',from_id='old')
        job=Job(self.root,'job')
        phase=job.phase('selection')
        phase.mkdir()
        events=phase/'selection-01.events.jsonl'
        message='Codex CLI não concluiu a decisão; consulte o evento local ou forneça JSON manual.'
        events.write_text(json.dumps({
            'type':'error',
            'message':'You hit your spend cap set by the owner of your workspace.'
        }),encoding='utf8')
        error=editorial_failure(job,message,set())
        self.assertIn('Limite de gastos do workspace do Codex atingido',error)
        self.assertEqual(editorial_failure(job,message,{events}),message)

        with patch('pipeline.child',side_effect=[
                {'status':'done'}, {'status':'done'}, {'status':'blocked','error':error}]) as child, \
             patch('pipeline.stage_outputs',return_value={'asset':'hash'}), \
             patch('pipeline.output_files',return_value=[Path('asset')]), \
             patch('recovery.diagnose') as diagnose:
            outcome=run(job)
        self.assertEqual(outcome['next'],'selection')
        self.assertEqual(outcome['stages']['selection']['error'],error)
        self.assertEqual(child.call_count,3)
        diagnose.assert_not_called()

    def test_publish_gate_and_cancellation(self):
        enqueue(self.root,'job','Job',from_id='old',publish=True)
        job=Job(self.root,'job'); job.folder.mkdir(parents=True)
        with patch('pipeline.command') as call:
            with self.assertRaisesRegex(ValueError,'aprovação editorial'):
                run_stage(job,'publish',job.read())
            call.assert_not_called()
        save_json(job.folder/'review.local.json',{'decision':'approved'})
        save_json(job.folder/'publicacao.local.json',dict(titulo='Faith',descricao='Fixture',hashtags='#Faith',
                                                           tags=['faith'],infantil=False,sintetico=False))
        save_json(job.folder/'creditos.json',dict(title='Faith',preacher='Speaker',church='Church',
                                                  preached='2026-12-22',source='https://example.org/sermon'))
        with patch('pipeline.command',return_value='https://youtu.be/test\nAgendamento confirmado: 22/12/2026 18:00 (Brasília)') as call:
            run_stage(job,'publish',job.read())
            self.assertTrue(read_json(job.folder/'publication-result.local.json')['published'])
            bundle=read_json(self.root/'metadados'/'Job'/'metadados.json')
            self.assertEqual(bundle['publicacao']['url'],'https://youtu.be/test')
            call.assert_called_once()
        data=job.read()
        data.update(formats=['long','shorts'],publish_short=True)
        confirmations={'url':'https://youtu.be/test','short_url':'https://youtu.be/short',
                       'scheduled':'22/12/2026 18:00 (Brasília)'}
        with patch('pipeline.command',return_value='Produção agendada: '+json.dumps(confirmations)) as call:
            run_stage(job,'publish',data)
            self.assertIn('agendar-producao',call.call_args.args)
            result=read_json(job.folder/'publication-result.local.json')
            self.assertEqual(result['short_url'],confirmations['short_url'])
            self.assertFalse(result['offer_short'])
        job.cancel.touch()
        with self.assertRaisesRegex(ValueError,'cancelado'):
            run(job)

    def test_local_source_defers_credits(self):
        source=self.root/'clip.mp4'; source.write_bytes(b'video fixture')
        enqueue(self.root,'job','Job',file=source,publish=True)
        job=Job(self.root,'job')
        with patch('pipeline.probe',return_value=({'codec_type':'video'},{'codec_type':'audio'},5)):
            run_stage(job,'source',job.read())
        before=stage_outputs('source',job,job.read())
        self.assertEqual(set(before),{'midia/job/source.mp4'})
        self.assertFalse(any(read_json(job.folder/'creditos.json').values()))
        from youtube import metadata
        save_json(job.folder/'publicacao.local.json',dict(titulo='Faith',descricao='Fixture',hashtags='#Faith',tags=['faith'],infantil=False,sintetico=False))
        self.assertEqual(metadata(job.folder,require_credits=False)['snippet']['title'],'Faith')
        with self.assertRaises(ValueError): metadata(job.folder)
        with patch('pipeline.command') as upload:
            with self.assertRaisesRegex(ValueError,'Créditos pendentes'):
                run_stage(job,'publish',job.read())
            upload.assert_not_called()
        save_json(job.folder/'creditos.json',dict(title='Example',preacher='Speaker',church='Church',preached='2026',source='https://example.org'))
        self.assertEqual(stage_outputs('source',job,job.read()),before)
        self.assertIn('Preacher — Speaker',metadata(job.folder)['snippet']['description'])

    def test_resolve_backend_dispatches_without_legacy_render(self):
        enqueue(self.root,'job','Job',from_id='old',settings=dict(config(),render_backend='resolve_mcp'))
        job=Job(self.root,'job')
        with patch('resolve_worker.build') as native,patch('pipeline.build') as legacy:
            run_stage(job,'render',job.read())
            native.assert_called_once(); legacy.assert_not_called()

    def test_targeted_review_creates_bounded_revision(self):
        settings=dict(config(),editorial_mode='codex',max_auto_revisions=1)
        enqueue(self.root,'parent','Parent',from_id='source',settings=settings)
        enqueue(self.root,'revised','Parent-v2',from_id='parent',settings=settings)
        parent=Job(self.root,'parent'); revised=Job(self.root,'revised')
        parent.folder.mkdir(parents=True); revised.folder.mkdir(parents=True)
        a=parent.read(); a.update(status='blocked',stages={'review':{'status':'blocked'}}); parent.save(a)
        save_json(parent.folder/'review.local.json',{'decision':'targeted_revision','issues':['fix'],'limitations':[]})
        b=revised.read(); b['revision_count']=1; revised.save(b)
        def prepare(job,data):
            data['revision_job']=revised.id; job.save(data); return revised
        with patch('revisao.prepare',side_effect=prepare) as correction,patch('pipeline.child',return_value={'status':'done'}),patch('pipeline.stage_outputs',return_value={'media':'hash'}),patch('pipeline.output_files',return_value=[Path('asset')]):
            result=run(parent,resume=True)
            self.assertEqual(result['id'],'revised'); self.assertEqual(result['status'],'ready_local')
            self.assertEqual(parent.read()['revision_job'],'revised'); correction.assert_called_once()
        from revisao import pending_targeted
        b=revised.read(); b.update(status='blocked',stages={'review':{'status':'blocked'}}); revised.save(b)
        save_json(revised.folder/'review.local.json',{'decision':'targeted_revision','issues':['fix'],'limitations':[]})
        self.assertFalse(pending_targeted(revised,b))

    def test_revision_can_merge_overlaps_and_keep_an_opening_hook(self):
        from revisao import validate_revision_selection
        def segment(start,end):
            return dict(start=start,end=end)
        original=[segment(20,22),segment(10,19),segment(24,32),segment(31.8,38)]
        corrected=[segment(20,21.8),segment(10,19),segment(24,37.8)]
        validate_revision_selection(original,corrected)
        for invalid in ([corrected[1],corrected[0],corrected[2]],
                        [segment(20,21.8),segment(10,19),segment(23,38)],
                        [segment(24,34),segment(33,38)]):
            with self.assertRaises(ValueError):
                validate_revision_selection(original,invalid)

    def test_worker_follows_two_editorial_revisions_without_replaying_final_block(self):
        settings=dict(config(),editorial_mode='codex')
        self.assertEqual(settings['max_auto_revisions'],2)
        versions=[Job(self.root,identifier) for identifier in ('original','v2','v3')]
        for count,job in enumerate(versions):
            enqueue(self.root,job.id,job.id,from_id='source',settings=settings)
            data=job.read()
            data['revision_count']=count
            job.save(data)
        review={'decision':'targeted_revision','issues':['Corrigir os cartões bíblicos.'],'limitations':[]}

        def stage(job,name,timeout,attempt):
            if name=='review':
                job.folder.mkdir(parents=True)
                save_json(job.folder/'review.local.json',review)
                job.phase('review').mkdir()
                save_json(job.phase('review')/'review.json',review)
                return {'status':'blocked'}
            return {'status':'done'}

        def prepare(job,data):
            successor=versions[data['revision_count']+1]
            data['revision_job']=successor.id
            job.save(data)
            return successor

        with patch('pipeline.child',side_effect=stage) as child, \
             patch('pipeline.stage_outputs',return_value={}),patch('pipeline.output_files',return_value=[]), \
             patch('revisao.prepare',side_effect=prepare) as handoff,patch('recovery.diagnose') as diagnose:
            first=run(versions[0])
            calls=child.call_count
            resumed=run(versions[0],resume=True)
            self.assertEqual(child.call_count,calls)
        self.assertEqual(handoff.call_count,2)
        diagnose.assert_not_called()
        self.assertEqual((first['id'],resumed['id'],resumed['next']),('v3','v3','review'))
        self.assertIn('Limite de correções automáticas',resumed['stages']['review']['error'])
        self.assertIn(review['issues'][0],resumed['stages']['review']['error'])

    def test_selection_handles_do_not_include_adjacent_words(self):
        rows=[[[0.0,1.0,' Previous'],[1.0,1.5,' Trust'],[1.5,2.0,' God'],[2.0,3.0,' Next']]]
        selection={'segments':[dict(id='one',first_block='b000',last_block='b000',
                                    start_anchor='Trust',end_anchor='God',purpose='Faith')]}
        result=resolve_selection(rows,selection,3)[0]
        self.assertEqual((result['start'],result['end'],result['text']),(1.0,2.0,'trust god'))

    @unittest.skipUnless(os.environ.get('EDITOR_INTEGRATION')=='1','Requer FFmpeg e NVENC')
    def test_full_local_reuse_fixture(self):
        with chdir(self.root):
            f=Path('midia/old'); f.mkdir(parents=True); Path('exports').mkdir(); Path('edicao').mkdir()
            shutil.copy(ROOT/'edicao/titulos.ass','edicao')
            command('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','5','-c:v','libx264','-preset','ultrafast','-c:a','aac',f/'source.mp4')
            command('ffmpeg','-v','error','-f','lavfi','-i','color=size=1920x1080:color=black','-frames:v','1','exports/Old-thumbnail.jpg')
            save_json(f/'creditos.json',dict(title='Example',preacher='Speaker',church='Church',preached='2026',source='https://example.org'))
            save_json(f/'publicacao.local.json',dict(titulo='Example',descricao='Example',hashtags='#Faith',tags=['faith'],infantil=False,sintetico=False))
            (f/'transcript.jsonl').write_text(json.dumps([[1,1.4,' Faith'],[1.4,1.8,' comes']])+'\n')
            (f/'plano.txt').write_text('> 0.5 4.5 Faith\n')
            enqueue(self.root,'fixture','Fixture',from_id='old',reuse_name='Old',settings=dict(config(),render_backend='ffmpeg'))
            job=Job(self.root,'fixture')
            result=run(job)
            self.assertEqual(result['status'],'blocked',result)
            self.assertEqual(result['next'],'review',result)
            self.assertEqual(read_json(job.folder/'validacao.local.json')['status'],'passed')
            movie=Path('exports/Fixture.mp4'); prior=movie.stat().st_mtime_ns
            save_json(job.phase('review')/'review.json',{'decision':'approved','issues':[],'limitations':['technical fixture']})
            self.assertEqual(run(job,resume=True)['status'],'ready_local')
            self.assertEqual(movie.stat().st_mtime_ns,prior)
            self.assertFalse(read_json(job.folder/'publication-result.local.json')['published'])

    @unittest.skipUnless(os.environ.get('EDITOR_INTEGRATION')=='1','Requer FFmpeg e NVENC')
    def test_structured_fixture_from_local_file(self):
        with chdir(self.root):
            Path('edicao').mkdir(); shutil.copy(ROOT/'edicao/titulos.ass','edicao')
            command('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','5','-c:v','libx264','-preset','ultrafast','-c:a','aac','test.mp4')
            command('ffmpeg','-v','error','-f','lavfi','-i','color=size=640x480:color=blue','-frames:v','1','art.jpg')
            save_json(Path('credits.json'),dict(title='Fixture',preacher='Speaker',church='Church',preached='2026',source='https://example.org'))
            asset=register(self.root,Path('art.jpg'),title='Faith',author='Fixture',source_url='https://example.org',evidence_url='https://example.org',license='Public domain',tags='faith',approved=True)
            enqueue(self.root,'structured','Structured',file=Path('test.mp4'),formats=('long','shorts'),publish=True,settings=dict(config(),render_backend='ffmpeg'))
            job=Job(self.root,'structured'); job.folder.mkdir(parents=True)
            rows=[[1,1.4,' Faith'],[1.4,1.8,' comes'],[1.8,2.1,' by'],[2.1,2.5,' hearing'],[2.5,3.1,' the'],[3.1,3.5,' Word.']]
            (job.folder/'transcript.jsonl').write_text(json.dumps(rows)+'\n')
            entry=dict(id='one',first_block='b000',last_block='b000',start_anchor='Faith comes',end_anchor='the Word',purpose='Faith Comes',theme='faith')
            inputs={
                'selection':{'schema_version':'1.0','segments':[entry],'short_candidates':[entry]},
                'direction':{'schema_version':'1.0','scenes':[dict(segment_id='one',start_anchor='Faith comes',end_anchor='the Word',style='imagem',asset_id=asset,label='FAITH',size=60,lines=[dict(anchor='Faith comes',text='Faith comes',highlight=False),dict(anchor='the Word',text='the Word',highlight=True)])],
                             'thumbnail':dict(asset_id=asset,headline=['FAITH COMES'],template='historico',context='FIXTURE',focus_x=.5,focus_y=.5,zoom=1.0)},
                'metadata':dict(titulo='Faith',descricao='Fixture',hashtags='#Faith',tags=['faith'],infantil=False,sintetico=False),
                'review':dict(decision='approved',issues=[],limitations=['synthetic fixture'])}
            for phase,result in inputs.items():
                job.phase(phase).mkdir(); save_json(job.phase(phase)/f'{phase}.json',result)
            result=run(job)
            self.assertEqual(result['status'],'blocked',result)
            self.assertEqual(result['next'],'publish',result)
            self.assertIn('Créditos pendentes',result['stages']['publish']['error'])
            self.assertEqual(read_json(job.folder/'validacao.local.json')['status'],'passed')
            self.assertEqual(len(read_json(job.folder/'shorts-result.local.json')),1)
            movie=Path('exports/Structured.mp4'); prior=movie.stat().st_mtime_ns
            shutil.copy('credits.json',job.folder/'creditos.json')
            def publish_only(job,stage,timeout,attempt):
                self.assertEqual(stage,'publish')
                run_stage(job,stage,job.read())
                return {'status':'done'}
            with patch('pipeline.child',side_effect=publish_only),patch('pipeline.command',return_value=
                    'Produção agendada: '+json.dumps({'url':'https://youtu.be/test','short_url':'https://youtu.be/short',
                                                      'scheduled':'22/12/2026 18:00 (Brasília)'})):
                resumed=run(job,resume=True)
            self.assertEqual(resumed['status'],'scheduled',resumed)
            self.assertEqual(movie.stat().st_mtime_ns,prior)
