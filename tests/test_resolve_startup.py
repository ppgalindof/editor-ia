from pathlib import Path
import hashlib
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scr'))
from etapa_ia import Pending, read_json
from resolve_worker import ensure_ready, dispatch, letterbox_crop, resolve_source


class ResolveStartupTests(unittest.TestCase):
    def test_embedded_landscape_bars_are_detected_across_samples(self):
        video={'width':720,'height':480,'sample_aspect_ratio':'1:1'}
        crop=Mock(returncode=0,stderr='crop=720:404:0:38')
        full=Mock(returncode=0,stderr='crop=720:480:0:0')
        with patch('resolve_worker.executable',return_value='ffmpeg'), \
             patch('resolve_worker.subprocess.run',return_value=crop) as run:
            self.assertEqual(letterbox_crop(Path('source.mp4'),video,420),'crop=720:404:0:38')
            self.assertEqual(run.call_count,3)
        with patch('resolve_worker.executable',return_value='ffmpeg'), \
             patch('resolve_worker.subprocess.run',side_effect=[crop,full,crop]):
            self.assertIsNone(letterbox_crop(Path('source.mp4'),video,420))

    def test_revision_reuses_conformed_source_with_same_source_digest(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); original=root/'original'; revision=root/'revision'
            original.mkdir(); revision.mkdir()
            (revision/'source.mp4').write_bytes(b'source')
            digest=hashlib.sha256(b'source').hexdigest()[:16]
            name=f'source-resolve-v2-{digest}.mp4'
            (original/name).write_bytes(b'conformed')
            video={'width':720,'height':480,'avg_frame_rate':'25/1','r_frame_rate':'25/1'}
            conformed={'width':1280,'height':720,'avg_frame_rate':'30/1'}
            with patch('resolve_worker.probe',side_effect=[(video,{'codec_name':'aac'},10),(conformed,{},10)]), \
                 patch('resolve_worker.command') as ffmpeg:
                path,_,_=resolve_source(revision,original)
            self.assertEqual(path.read_bytes(),b'conformed')
            ffmpeg.assert_not_called()

    def test_slow_startup_is_waited_for_before_using_codex(self):
        with TemporaryDirectory() as temp:
            directory=Path(temp)
            ready=Mock(); ready.GetVersionString.return_value='21.2.0'
            with patch('resolve_worker.connect',side_effect=[Pending('starting'),Pending('starting'),ready]), \
                 patch('resolve_worker.resolve_running',side_effect=[False,True]), \
                 patch('resolve_worker.launch_local') as launch,patch('resolve_worker.time.sleep'), \
                 patch('resolve_worker.time.monotonic',side_effect=[0,1,65,70]):
                ensure_ready(directory,{'resolve_startup_timeout_seconds':300})
            launch.assert_called_once()
            self.assertEqual(read_json(directory/'startup.local.json'),{'status':'ready','elapsed_seconds':70,'timeout_seconds':300})

    def test_existing_process_is_not_relaunched(self):
        with TemporaryDirectory() as temp:
            directory=Path(temp)
            ready=Mock(); ready.GetVersionString.return_value='21.2.0'
            with patch('resolve_worker.connect',side_effect=[Pending('starting'),ready]), \
                 patch('resolve_worker.resolve_running',return_value=True), \
                 patch('resolve_worker.launch_local') as launch,patch('resolve_worker.time.sleep'):
                ensure_ready(directory,{'resolve_startup_timeout_seconds':300})
            launch.assert_not_called()

    def test_unavailable_resolve_does_not_invoke_codex(self):
        with TemporaryDirectory() as temp:
            directory=Path(temp); (directory/'ResolveMCP.exe').touch()
            manifest=directory/'manifest.json'
            manifest.write_text('{"receipt":"'+(directory/'receipt.json').as_posix()+'"}',encoding='utf8')
            with patch('resolve_worker.INSTALL',directory), \
                 patch('resolve_worker.connect',side_effect=Pending('starting')), \
                 patch('resolve_worker.time.monotonic',side_effect=[0,300]), \
                 patch('resolve_worker.subprocess.run') as cli:
                with self.assertRaisesRegex(Pending,'300s'):
                    dispatch(directory,manifest,{'resolve_startup_timeout_seconds':300})
            cli.assert_not_called()
            self.assertEqual(read_json(directory/'startup.local.json')['status'],'timeout')

    def test_python_dispatches_each_cut_without_codex(self):
        from fonte import save_json
        with TemporaryDirectory() as temp:
            directory=Path(temp); manifest=directory/'manifest.json'; receipt=directory/'receipt.json'
            save_json(manifest,{'project':'Test','receipt':str(receipt),'cuts':[{},{}]})
            resolve=Mock()
            def render(*_):
                save_json(receipt,{'render_id':'test'})
                return {'render_id':'test'}
            with patch('resolve_worker.ensure_ready'),patch('resolve_worker.connect',return_value=resolve), \
                 patch('resolve_native.prepare',return_value={'edited':[]}),patch('resolve_native.edit_cut') as edit, \
                 patch('resolve_native.render_preview',side_effect=render),patch('resolve_worker.subprocess.run') as cli:
                self.assertEqual(dispatch(directory,manifest,{},'preview'),{'render_id':'test'})
                self.assertEqual([call.args[-1] for call in edit.call_args_list],[0,1])
                cli.assert_not_called()
