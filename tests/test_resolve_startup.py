from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scr'))
from etapa_ia import Pending, read_json
from resolve_worker import ensure_ready, dispatch, letterbox_crop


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
            with patch('resolve_worker.INSTALL',directory), \
                 patch('resolve_worker.connect',side_effect=Pending('starting')), \
                 patch('resolve_worker.time.monotonic',side_effect=[0,300]), \
                 patch('resolve_worker.subprocess.run') as cli:
                with self.assertRaisesRegex(Pending,'300s'):
                    dispatch(directory,directory/'manifest.json',{'resolve_startup_timeout_seconds':300})
            cli.assert_not_called()
            self.assertEqual(read_json(directory/'startup.local.json')['status'],'timeout')
