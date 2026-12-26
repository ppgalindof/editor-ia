from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scr'))
from monitor import STAGES, production_progress, snapshot


class MonitorTests(unittest.TestCase):
    def test_overall_progress_uses_completed_stages_and_current_final_render(self):
        with TemporaryDirectory() as tmp:
            control=Path(tmp); media=control/'media'; media.mkdir()
            started=datetime.now(timezone.utc)
            state={'status':'running','name':'Sermon','stages':{stage:{'status':'done'} for stage in STAGES[:6]}}
            state['stages']['render']={'status':'running','started_at':started.isoformat()}
            preview=control/'resolve'; preview.mkdir()
            (preview/'preview.progress.json').write_text(json.dumps({'render_status':'Rendering','percent':80}))
            self.assertEqual(production_progress(control,state,media),('render',6,54))
            report=media/'progresso.local.json'
            report.write_text(json.dumps({'render_status':'Rendering','percent':72}))
            self.assertEqual(production_progress(control,state,media),('render',6,61))
            state['stages']['render']['started_at']=(started+timedelta(minutes=1)).isoformat()
            self.assertEqual(production_progress(control,state,media),('render',6,54))
            state['stages']={stage:{'status':'done'} for stage in STAGES}
            self.assertEqual(production_progress(control,state,media),(None,len(STAGES),100))

    def test_local_and_codex_activity_with_reported_tokens(self):
        with TemporaryDirectory() as tmp:
            control=Path(tmp)
            now=datetime.now(timezone.utc)
            start=(now-timedelta(seconds=1)).isoformat()
            record={'status':'running','attempts':1,'started_at':start}
            state={'created_at':start,'status':'running','stages':{'direction':record}}
            lines,activity,summary=snapshot(control,state)
            self.assertIn('Python local',activity)
            self.assertIn('sem tokens do Codex',activity)
            self.assertIn('0 chamada(s)',summary)
            directory=control/'creative'; directory.mkdir()
            events=directory/'creative-01.events.jsonl'; events.touch()
            lines,activity,summary=snapshot(control,state)
            self.assertIn('Codex — Direção artística e metadados',activity)
            self.assertIn('1 em andamento',summary)
            self.assertEqual(sum(actor=='Codex' for _,actor,_ in lines),1)
            (directory/'creative-01.metrics.json').write_text(json.dumps({'usage_events':1,'input_new':1200,'cached_input_tokens':8500,'output_tokens':150}),encoding='utf8')
            lines,activity,summary=snapshot(control,state)
            self.assertIn('Python local',activity)
            self.assertIn('1.350 tokens',summary)
            self.assertIn('8.500 em cache',summary)
            self.assertEqual(sum(actor=='Codex' for _,actor,_ in lines),2)

    def test_completed_stage_and_interrupted_invocation(self):
        with TemporaryDirectory() as tmp:
            control=Path(tmp)
            now=datetime.now(timezone.utc)
            start=(now-timedelta(seconds=5)).isoformat()
            record={'status':'blocked','attempts':1,'started_at':start,'finished_at':now.isoformat(),'elapsed':5,'error':'Aguardando revisão.\nDetalhe extenso'}
            state={'status':'blocked','stages':{'selection':record}}
            directory=control/'selection'; directory.mkdir(); (directory/'selection-01.events.jsonl').touch()
            lines,activity,summary=snapshot(control,state)
            self.assertEqual(activity,'Aguardando operador')
            self.assertIn('1 sem uso informado',summary)
            self.assertTrue(any('Aguardando revisão.' in msg for _,_,msg in lines))
            self.assertFalse(any('Detalhe extenso' in msg for _,_,msg in lines))

    def test_derived_short_reports_editorial_preview_instead_of_local_wait(self):
        with TemporaryDirectory() as tmp:
            control=Path(tmp); start=datetime.now(timezone.utc).timestamp()-1
            directory=control/'short-01-timeline-review-01'; directory.mkdir()
            (directory/'timeline_review-01.events.jsonl').touch()
            state={'status':'scheduled','stages':{}}
            _,activity,summary=snapshot(control,state,short_started=start)
            self.assertIn('Codex',activity)
            self.assertIn('Revisão da prévia',activity)
            self.assertIn('1 em andamento',summary)

    def test_resolve_startup_is_reported_as_local_wait(self):
        with TemporaryDirectory() as tmp:
            control=Path(tmp); directory=control/'resolve'; directory.mkdir()
            started=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
            state={'status':'running','config':{'render_backend':'resolve_mcp'},'stages':{'render':{'status':'running','started_at':started}}}
            (directory/'startup.local.json').write_text(json.dumps({'status':'starting','elapsed_seconds':67,'timeout_seconds':300}),encoding='utf8')
            _,activity,summary=snapshot(control,state)
            self.assertIn('Python local — Aguardando inicialização do DaVinci Resolve',activity)
            self.assertIn('1min 07s',activity)
            self.assertIn('0 chamada(s)',summary)

    def test_resolve_preview_reports_render_percentage(self):
        with TemporaryDirectory() as tmp:
            control=Path(tmp); directory=control/'resolve'; directory.mkdir()
            started=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
            state={'status':'running','config':{'render_backend':'resolve_mcp'},'stages':{'render':{'status':'running','started_at':started}}}
            (directory/'preview.progress.json').write_text(json.dumps({'render_status':'Rendering','percent':22}),encoding='utf8')
            _,activity,summary=snapshot(control,state)
            self.assertIn('Renderizando no DaVinci Resolve (22%',activity)
            self.assertIn('0 chamada(s)',summary)

    def test_resolve_source_conversion_is_distinguished_from_render(self):
        with TemporaryDirectory() as tmp:
            control=Path(tmp); media=control/'media'; media.mkdir()
            started=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
            state={'status':'running','config':{'render_backend':'resolve_mcp'},
                   'stages':{'render':{'status':'running','started_at':started}}}
            (media/'source-resolve-v2-fixture.working.mp4').touch()
            _,activity,_=snapshot(control,state,media=media)
            self.assertIn('Adaptando a gravação',activity)


if __name__=='__main__': unittest.main()
