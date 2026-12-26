from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scr'))
from fonte import save_json
from pipeline import Job, config
from resolve_edit import apply_plan, dispatch_checked, editorial_render, plan_checkpoint, select_frames, prepare_score
from etapa_ia import Pending, read_json


def example(root):
    card={'start':10,'end':50,'rows':[{'frame':20,'text':'Faith'}],'style':'imagem','size':60}
    layout={'project':'fixture','timeline':'Test','source':str(root/'source.mp4'),'width':1280,'height':720,'rate':'30',
            'cuts':[{'title':'Test','in_frame':0,'out_frame':60,'frames':60,'timeline_frame':0,'cards':[],
                     'plates':[{'start':5,'end':55,'path':'art.png','cards':[card]}]}],
            'total_frames':60,'receipt':str(root/'receipt.json'),'output':str(root/'final.mp4'),
            'output_dir':str(root),'output_name':'final','drt':str(root/'final.drt'),'drp':str(root/'final.drp')}
    card_edit=dict(x=.1,y=.4,size=62,shade=.7,fade_in=5,fade_out=7)
    art=dict(focus_x=.3,focus_y=.6,zoom_start=1.02,zoom_end=1.08,width_fraction=.6,fade_in=10,fade_out=8,cards=[card_edit])
    plan=dict(voice_lufs=-16,music_lufs=-35,end_fade_frames=15,cuts=[dict(camera_zoom=1.04,focus_x=.5,focus_y=.5,cards=[],plates=[art])])
    return layout,plan


class EditorialTimelineTests(unittest.TestCase):
    def test_direct_render_uses_one_plan_at_delivery_resolution_and_resumes(self):
        for vertical in (False,True):
            with self.subTest(vertical=vertical),TemporaryDirectory() as temp:
                root=Path(temp); job=Job(root,'job'); directory=job.phase('shorts' if vertical else 'resolve')
                directory.mkdir(parents=True)
                layout,plan=example(directory)
                if vertical: layout.update(vertical=True,width=1080,height=1920)
                prefix='short-01-' if vertical else ''
                data={'config':config()}
                manifests=[]

                def plan_once(job,data,phase,plan_dir,context,images):
                    self.assertEqual(phase,'timeline')
                    save_json(plan_dir/'timeline.json',plan)
                    return plan

                def render(job,data,directory,path,action):
                    self.assertEqual(action,'render_direct')
                    manifest=read_json(path)
                    manifests.append(manifest)
                    state=Path(manifest['assembly_state'])
                    save_json(state,{'edited':[0]})
                    return {}

                with patch('resolve_edit.plan_evidence',return_value=({},[])) as evidence, \
                     patch('resolve_edit.ask',side_effect=plan_once) as ask,patch('resolve_edit.dispatch_checked',side_effect=render):
                    editorial_render(job,data,layout,directory,prefix)
                    editorial_render(job,data,dict(layout,project='different generated name'),directory,prefix)
                ask.assert_called_once()
                evidence.assert_called_once()
                self.assertEqual(manifests[0],manifests[1])
                self.assertEqual((manifests[0]['width'],manifests[0]['height']),(layout['width'],layout['height']))
                self.assertEqual(manifests[0]['output'],layout['output'])
                self.assertFalse(list(directory.glob('*preview*.manifest.json')))
                self.assertEqual(read_json(plan_checkpoint(directory,data['config'],prefix))['plan'],plan)

    def test_recovery_preview_resumes_native_work_without_dispatching_to_codex(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); job=Job(root,'job'); request=root/'recovery.json'
            receipt=root/'receipt.json'
            result={'project':'recovery','timeline':'fixture','output':str(root/'preview.mp4')}
            save_json(request,dict(result,receipt=str(receipt),cuts=[{}, {}, {}]))
            resolve=object()
            with patch('resolve_worker.ensure_ready'),patch('resolve_worker.connect',return_value=resolve), \
                 patch('resolve_worker.dispatch') as codex, \
                 patch('resolve_native.prepare',return_value={'edited':[0]}) as prepare, \
                 patch('resolve_native.edit_cut') as edit, \
                 patch('resolve_native.render_preview',side_effect=lambda *_: save_json(receipt,result)) as render:
                self.assertEqual(dispatch_checked(job,{'config':config()},root,request,'preview_recovery'),result)
                self.assertEqual(dispatch_checked(job,{'config':config()},root,request,'preview_recovery'),result)
            prepare.assert_called_once_with(resolve,request)
            self.assertEqual(edit.call_args_list,[call(resolve,request,1),call(resolve,request,2)])
            render.assert_called_once_with(resolve,request)
            codex.assert_not_called()

    def test_approved_export_uses_resolve_without_a_new_codex_call(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); job=Job(root,'job'); request=root/'approved.json'
            receipt=root/'receipt.json'
            result={'project':'approved','timeline':'fixture','output':str(root/'final.mp4')}
            save_json(request,dict(result,receipt=str(receipt)))
            resolve=object()
            with patch('resolve_worker.ensure_ready'),patch('resolve_worker.connect',return_value=resolve), \
                 patch('resolve_worker.dispatch') as codex,patch('pipeline.editorial_budget') as budget, \
                 patch('resolve_native.render_approved',side_effect=lambda *_: save_json(receipt,result)) as render:
                self.assertEqual(dispatch_checked(job,{'config':config()},root,request,'render_approved'),result)
            render.assert_called_once_with(resolve,request)
            codex.assert_not_called()
            budget.assert_not_called()

    def test_soundtrack_gain_uses_the_editor_target_and_preserves_source(self):
        with TemporaryDirectory() as temp:
            source=Path(temp)/'score.wav'; source.write_bytes(b'original')
            measurement=type('Result',(),{'returncode':0,'stderr':'Summary:\n I: -42.5 LUFS\n Peak: -29.0 dBFS'})()
            def ffmpeg(*args):
                self.assertIn('volume=10.500dB',args)
                Path(args[-1]).write_bytes(b'leveled')
            with patch('resolve_edit.subprocess.run',return_value=measurement),patch('resolve_edit.command',side_effect=ffmpeg):
                target=prepare_score(source,-32)
            self.assertEqual(source.read_bytes(),b'original')
            self.assertEqual(target.read_bytes(),b'leveled')
            self.assertEqual(target.name,'score-lufs-32.wav')

    def test_complete_plan_is_compiled_without_arbitrary_choices(self):
        with TemporaryDirectory() as temp:
            layout,plan=example(Path(temp))
            edited=apply_plan(layout,plan)
            cut=edited['cuts'][0]; plate=cut['plates'][0]
            self.assertEqual(cut['edit']['camera_zoom'],1.04)
            self.assertEqual(plate['edit']['focus_x'],.3)
            self.assertEqual(plate['cards'][0]['edit']['size'],62)
            self.assertNotIn('edit',layout['cuts'][0])
            self.assertTrue(0<max(select_frames(layout))<2)
            plan['cuts'][0]['plates']=[]
            with self.assertRaises(Pending): apply_plan(layout,plan)

    def test_revised_preview_is_approved_before_final_render(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); job=Job(root,'job'); directory=job.phase('resolve'); directory.mkdir(parents=True)
            old_preview=directory/'preview-01.mp4'; old_preview.write_bytes(b'preserved older composition')
            layout,plan=example(directory); corrected=deepcopy(plan); corrected['cuts'][0]['camera_zoom']=1.08
            settings={'config':dict(config(),max_auto_revisions=1,resolve_preflight=True),'stages':{'render':{'extra_preview':1}}}
            actions=[]
            def mcp(job,data,directory,path,action):
                request=read_json(path); actions.append((action,request))
                Path(request['output']).write_bytes(b'fixture')
                result={k:request[k] for k in ('project','timeline','output')}
                result['render_id']='fixture'; save_json(Path(request['receipt']),result)
                return result
            decisions=[plan,{'decision':'adjust','issues':['zoom'],'limitations':[],'plan':corrected},
                       {'decision':'approved','issues':[],'limitations':['frames only'],'plan':corrected}]
            with patch('resolve_edit.plan_evidence',return_value=({},[])),patch('resolve_edit.ask',side_effect=decisions), \
                 patch('resolve_edit.dispatch_checked',side_effect=mcp),patch('resolve_worker.wait_render'), \
                 patch('resolve_edit.mosaics',return_value=([],[])),patch('resolve_edit.validate',return_value={'duration_seconds':2}):
                editorial_render(job,settings,layout,directory)
            self.assertEqual([action for action,_ in actions],['preview','preview_recovery','render_approved'])
            self.assertNotEqual(actions[0][1]['project'],actions[1][1]['project'])
            self.assertEqual(actions[1][1]['project'],actions[2][1]['project'])
            self.assertEqual(actions[1][1]['cuts'][0]['edit']['camera_zoom'],1.08)
            self.assertEqual(read_json(directory/'timeline-approved.local.json')['plan'],corrected)
            self.assertEqual(old_preview.read_bytes(),b'preserved older composition')

    def test_preview_rejection_cannot_render_final(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); job=Job(root,'job'); directory=job.phase('resolve'); directory.mkdir(parents=True)
            layout,plan=example(directory)
            decisions=[plan,{'decision':'human_review','issues':['composition'],'limitations':[],'plan':plan}]
            def draft(job,data,directory,path,action):
                self.assertEqual(action,'preview'); request=read_json(path)
                Path(request['output']).write_bytes(b'fixture'); return {}
            with patch('resolve_edit.plan_evidence',return_value=({},[])),patch('resolve_edit.ask',side_effect=decisions), \
                 patch('resolve_edit.dispatch_checked',side_effect=draft) as mcp,patch('resolve_worker.wait_render'), \
                 patch('resolve_edit.mosaics',return_value=([],[])),patch('resolve_edit.validate',return_value={}):
                with self.assertRaises(Pending): editorial_render(job,{'config':dict(config(),resolve_preflight=True)},layout,directory)
            mcp.assert_called_once()
            self.assertFalse(Path(layout['receipt']).exists())

    def test_preview_content_issue_requests_automatic_revision(self):
        from revisao import pending_targeted
        with TemporaryDirectory() as temp:
            root=Path(temp); job=Job(root,'job'); directory=job.phase('resolve'); directory.mkdir(parents=True); job.folder.mkdir(parents=True)
            layout,plan=example(directory)
            data={'config':dict(config(),editorial_mode='codex',max_auto_revisions=1,resolve_preflight=True),'status':'blocked','stages':{'render':{'status':'blocked'}}}
            decisions=[plan,{'decision':'targeted_revision','issues':['Trim dangling word'],'limitations':[],'plan':plan}]
            def draft(job,data,directory,path,action):
                self.assertEqual(action,'preview'); request=read_json(path)
                Path(request['output']).write_bytes(b'fixture'); return {}
            with patch('resolve_edit.plan_evidence',return_value=({},[])),patch('resolve_edit.ask',side_effect=decisions), \
                 patch('resolve_edit.dispatch_checked',side_effect=draft) as mcp,patch('resolve_worker.wait_render'), \
                 patch('resolve_edit.mosaics',return_value=([],[])),patch('resolve_edit.validate',return_value={}):
                with self.assertRaises(Pending): editorial_render(job,data,layout,directory)
            mcp.assert_called_once()
            self.assertTrue(pending_targeted(job,data))
            data['revision_count']=1
            self.assertFalse(pending_targeted(job,data))
