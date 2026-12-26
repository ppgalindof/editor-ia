from pathlib import Path
import hashlib
import os
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scr'))
from etapa_ia import Pending, read_json
from jsonio import save_json
from resolve_worker import build_short, ensure_ready, dispatch, launch_local, letterbox_crop, resolve_source
from shorts import resolve_opening_lines, short_title


class ResolveStartupTests(unittest.TestCase):
    def test_short_cover_can_use_a_reviewed_frame(self):
        from shorts import short_cover

        with TemporaryDirectory() as temp:
            root=Path(temp); output=root/'cover.jpg'
            with patch('shorts.command',side_effect=lambda *args: args[-1].touch()) as command:
                short_cover(root/'source.mp4',output,30,'Worship',root/'cover.ass',frame_at=15)
                self.assertEqual(command.call_args.args[command.call_args.args.index('-ss')+1],15)
                self.assertTrue(output.is_file())
                with self.assertRaisesRegex(ValueError,'dentro do vídeo'):
                    short_cover(root/'source.mp4',output,30,'Worship',root/'cover.ass',frame_at=30)
            command.assert_called_once()

    @unittest.skipUnless(os.name=='nt','Caminhos estendidos do Windows')
    def test_short_ffmpeg_and_validation_use_extended_paths(self):
        from shorts import normalize_short_audio, validate_short

        with TemporaryDirectory() as temp:
            directory=Path(temp)/('work-'+'x'*160)
            raw=directory/('source-'+'x'*120+'.mp4')
            output=raw.with_suffix('.audio.working.mp4')
            with patch('shorts.command') as command,patch('shorts.probe',return_value=({}, {}, 30)) as probe, \
                 patch('shorts.validate') as validate:
                normalize_short_audio(raw,output,-16)
                validate_short(output)
            prefix='\\\\?\\'
            self.assertIn(Path(prefix+str(raw)),command.call_args.args)
            self.assertEqual(command.call_args.args[-1],Path(prefix+str(output)))
            probe.assert_called_once_with(Path(prefix+str(output)))
            validate.assert_called_once_with(Path(prefix+str(output)),aspect=(9,16))

    def test_cold_start_requests_resolve_without_the_project_manager_window(self):
        with TemporaryDirectory() as temp:
            directory=Path(temp); executable=directory/'Resolve.exe'; executable.touch()
            with patch('resolve_worker.INSTALL',directory),patch('resolve_worker.subprocess.Popen') as popen:
                launch_local()
            self.assertEqual(popen.call_args.args[0],[str(executable),'-nogui'])

    def test_short_opening_wraps_spoken_sentences_for_portrait(self):
        anchor='Who is the father? Easy, right? God in Christ.'
        self.assertEqual(resolve_opening_lines(anchor),
                         ['Who is the father?','Easy, right?','God in Christ.'])
        self.assertEqual(short_title(anchor,'The Father’s Joy'),'Who is the father?')
        self.assertEqual(short_title('And we see here','The Father’s Joy'),'The Father’s Joy')

    def test_resumed_short_uses_the_approved_audio_target(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); directory=root/'shorts'; directory.mkdir()
            job=Mock(folder=root,root=root); job.phase.return_value=directory
            name='Sermon-Short-01'; output=root/f'{name}.mp4'
            raw=output.with_suffix('.working.mp4'); raw.touch()
            save_json(directory/f'{name}.receipt.json',{'output':str(raw)})
            save_json(directory/'short-01-timeline-approved.local.json',{'plan':{'voice_lufs':-15}})
            with patch('resolve_worker.resolve_source',return_value=(root/'source.mp4',{'avg_frame_rate':'30/1'},60)), \
                 patch('resolve_worker.wait_render'),patch('shorts.validate_short'), \
                 patch('shorts.normalize_short_audio',side_effect=lambda source,target,lufs: target.touch()) as mix:
                build_short(job,{'config':{'resolve_editorial':True}},name,{'start':0,'end':49},'Faith',output)
            mix.assert_called_once_with(raw,output.with_suffix('.audio.working.mp4'),-15)
            self.assertTrue(output.is_file())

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
            with patch('resolve_worker.INSTALL',directory), \
                 patch('resolve_worker.connect',side_effect=Pending('starting')), \
                 patch('resolve_worker.time.monotonic',side_effect=[0,300]), \
                 patch('resolve_worker.subprocess.run') as cli:
                with self.assertRaisesRegex(Pending,'300s'):
                    dispatch(directory,directory/'manifest.json',{'resolve_startup_timeout_seconds':300})
            cli.assert_not_called()
            self.assertEqual(read_json(directory/'startup.local.json')['status'],'timeout')
