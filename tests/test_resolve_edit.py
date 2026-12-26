from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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
                data={'config':dict(config(),resolve_preflight=True)}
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

    def test_final_edit_uses_mcp_and_reuses_the_receipt(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); job=Job(root,'job'); request=root/'direct.json'
            receipt=root/'receipt.json'
            result={'project':'final','timeline':'fixture','output':str(root/'final.mp4')}
            save_json(request,dict(result,receipt=str(receipt)))
            data={'config':config()}
            def dispatch(*args):
                save_json(receipt,result)
            with patch('resolve_worker.dispatch',side_effect=dispatch) as codex:
                self.assertEqual(dispatch_checked(job,data,root,request,'render_direct'),result)
                self.assertEqual(dispatch_checked(job,data,root,request,'render_direct'),result)
            codex.assert_called_once_with(root,request,data['config'],'render_direct')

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
