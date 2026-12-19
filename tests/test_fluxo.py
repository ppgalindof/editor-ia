"""Fluxo offline. EDITOR_INTEGRATION=1 também exercita FFmpeg e NVENC."""
from contextlib import chdir, redirect_stdout
from fractions import Fraction
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scr"))
from acervo import catalog
from editor import command, resume, probe
from fonte import download, extract, official, save_json
from graficos import align, card
from montagem_canal import build, export_video, parse, timeline
from movimento import frames
from shorts import crop_size, render_short, validate_short

PAGE = "https://www.sermonaudio.com/sermons/1234"
LINK = "https://cloud.sermonaudio.com/media/video/high/1234.mp4?download=true"
WORDS = [[[1, 1.3, " Our"], [1.4, 2, " Father,"]], [[2.4, 3, " in"], [3, 3.5, " heaven."]]]


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(chdir(tmp.name))
        self.enterContext(redirect_stdout(StringIO()))
        self.folder = Path("midia/test")
        self.folder.mkdir(parents=True)
        (self.folder/"transcript.jsonl").write_text("\n".join(map(json.dumps, WORDS)), encoding="utf8")

    def test_credits(self):
        snapshot = f'''- heading "Prayer" [level=1]
- link "Speaker":
  - /url: /speakers/1
- link "Church":
  - /url: /broadcasters/church
- row "Data 13 de dez. de 2026 dom.":
- link "Baixar 720p Vídeo":
  - /url: {LINK}
- link "Baixar 360p Vídeo":
  - /url: {LINK.replace('high','low')}'''
        fields, url = extract(snapshot, PAGE)
        self.assertEqual(fields, dict(title="Prayer", preacher="Speaker", church="Church",
                                      preached="13 de dez. de 2026"))
        self.assertEqual(url, LINK)
        self.assertFalse(official(LINK.replace('1234','999'), PAGE))
        self.assertFalse(official(LINK.replace('cloud.', 'other.'), PAGE))
        html = f'<h1>Faith &amp; Hope</h1><tr><td>Published</td><td>May 1, 2026</td></tr><a href="{LINK}">720p</a>'
        self.assertEqual(extract(html, PAGE), ({"title":"Faith & Hope"}, LINK))

    def test_resume_partial(self):
        identity = dict(id="test", total=4, validator="etag")
        save_json(self.folder/"download.local.json", identity)
        part = self.folder/"source.part"
        part.write_bytes(b'ab')
        def transfer(url, *args):
            self.assertIn('If-Range: etag', args)
            with part.open("ab") as file:
                file.write(b'cd')
        with patch("fonte.remote_identity", return_value=identity), patch("fonte.curl", transfer), \
             patch("fonte.probe", return_value=(True,True,5)):
            download(self.folder, LINK)
            self.assertEqual((self.folder/"source.mp4").read_bytes(), b'abcd')
            with self.assertRaises(ValueError):
                download(self.folder, LINK)

    def test_alignment_and_styles(self):
        self.assertEqual(align(WORDS, "father IN", 1, 3), 1.4)
        for words in ([], WORDS*2):
            with self.assertRaises(ValueError):
                align(words,"Our Father",0,4)
        plan = "> 0 5 Prayer\n+verso 0 4 70 MATTHEW 6:9 | auto Our Father | auto *in heaven"
        (self.folder/'plano.txt').write_text(plan, encoding='utf8')
        _, titles, _ = parse(self.folder, 6)
        self.assertEqual(titles[0][0][3], [(1,"Our Father"),(2.4,"*in heaven")])
        variants = {card(0, 3, "TEST", [(1, "Word")], style=s)
                    for s in ('verso','destaque','rodape','imagem')}
        self.assertEqual(len(variants),4)

    def test_illustrated_card_requires_image(self):
        (self.folder/'scene.jpg').touch()
        plan = self.folder/'plano.txt'
        scene = '> 0 5 Prayer\n@ 1 4 scene.jpg\n'
        illustrated = '+imagem 1 3.9 60 JOEL BEEKE | auto *Our Father | auto in heaven'
        plan.write_text(scene + illustrated, encoding='utf8')
        _, titles, _ = parse(self.folder, 6)
        self.assertEqual(titles[0][0][3], [(1.0, '*Our Father'), (2.4, 'in heaven')])
        for invalid in (scene.replace('@ 1 4 scene.jpg\n', ''), scene.replace('@ 1 4', '@ 2 4')):
            plan.write_text(invalid + illustrated, encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'única imagem'):
                parse(self.folder, 6)

    def test_catalog_cache(self):
        path = self.folder/'scene.jpg'
        path.touch()
        Path("midia/similar.jpg").touch()
        Path("midia/duplicate.jpg").touch()
        def fp(file):
            return dict(sha256='A', dhash=0) if file.name!='similar.jpg' else dict(sha256='B', dhash=3)
        with patch("acervo.fingerprint", side_effect=fp) as mock:
            self.assertEqual(len(catalog(self.folder)),2)
            self.assertEqual(catalog(self.folder, 'duplicate'), ['midia/duplicate.jpg'])
            self.assertEqual(mock.call_count,3)

    def test_copy_fallback(self):
        with patch("montagem_canal.run") as run, patch("montagem_canal.validate", side_effect=[ValueError(), None]):
            self.assertEqual(export_video(self.folder,'T','a','b',{},['-c:v','h264_nvenc'],True),'encode')
            self.assertIn('copy',run.call_args_list[0].args)
            self.assertIn('h264_nvenc',run.call_args_list[1].args)

    def test_ntsc_plan_and_timeline(self):
        fps = Fraction(30000, 1001)
        (self.folder/'plano.txt').write_text('> 0 10 First\n> 10 20 Second', encoding='utf8')
        cuts, _, _ = parse(self.folder, 21, fps)
        frames = [round((end-start)*fps) for start,end,_ in cuts]
        self.assertEqual(frames, [300, 299])
        data = dict(fps='30000/1001', score='score.wav', cuts=[
            dict(title='First', frames=frames[0], timeline_in=0, media=str(self.folder/'a.mov')),
            dict(title='Second', frames=frames[1], timeline_in=float(frames[0]/fps), media=str(self.folder/'b.mov')),
        ])
        timeline(self.folder, data, 'ntsc')
        root = ET.parse(self.folder/'ntsc.xml')
        self.assertEqual(root.findtext('.//sequence/rate/ntsc'), 'TRUE')
        self.assertEqual(root.findtext('.//sequence/rate/timebase'), '30')
        self.assertEqual(root.findtext('.//sequence/duration'), '599')
        self.assertEqual(root.findall('.//video/track/clipitem')[1].findtext('start'), '300')
        data.update(width=1920, height=1080)
        timeline(self.folder, data, 'ntsc-1080')
        root = ET.parse(self.folder/'ntsc-1080.xml')
        samples = root.findall('.//samplecharacteristics[width]')
        self.assertEqual(len(samples), 3)
        for sample in samples:
            self.assertEqual((sample.findtext('width'), sample.findtext('height')), ('1920', '1080'))

    @unittest.skipUnless(os.environ.get('EDITOR_INTEGRATION')=='1', 'Requer NVENC, NumPy e FFmpeg')
    def test_interrupt_and_resume(self):
        Path('edicao').mkdir()
        shutil.copy(ROOT/'edicao/titulos.ass','edicao')
        command('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x360:rate=30',
                '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','10',
                '-c:v','libx264','-preset','ultrafast','-c:a','aac',self.folder/'source.mp4')
        command('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x480',
                '-frames:v','1',self.folder/'scene.png')
        plan = ("> 0.5 4.7 Prayer\n@ 0.6 4.6 scene.png\n"
                "+imagem 0.6 4.6 70 MATTHEW 6:9 | auto Our Father | auto *in heaven\n"
                "> 5 9.1 Response\n@ 5.1 7 scene.png\n+rodape 5.1 7 60 | 5.2 Response\n+destaque 7 9 90 | 7.1 *Faith")
        (self.folder/'plano.txt').write_text(plan, encoding='utf8')
        with patch('montagem_canal.score', side_effect=RuntimeError("interrompido")):
            with self.assertRaisesRegex(RuntimeError,'interrompido'):
                build(self.folder, 'Test')
        render = self.folder/'render'
        chapters = {f:f.stat().st_mtime_ns for f in render.glob('*.mov')}
        self.assertEqual(len(chapters),2)
        args = SimpleNamespace(url=None, pagina=None, nome=None, modelo='base',cpu=True,recodificar=False)
        resume(self.folder, args)
        result = Path('exports/Test.mp4')
        self.assertTrue(result.is_file())
        self.assertEqual(chapters, {f:f.stat().st_mtime_ns for f in render.glob('*.mov')})
        self.assertFalse(list(self.folder.rglob('*.srt')))
        state = json.loads((self.folder/'progresso.local.json').read_text(encoding='utf8'))
        self.assertEqual(state['mode'], 'copy')
        self.assertEqual(len(ET.parse(render/'Test.xml').findall('.//video/track/clipitem')),2)
        resume(self.folder, args)
        self.assertEqual(result.stat().st_mtime_ns, state['mtime'])
        build(self.folder, 'Test-v2', reencode=True)
        state = json.loads((self.folder/'progresso.local.json').read_text(encoding='utf8'))
        self.assertEqual(state['mode'], 'encode')

    @unittest.skipUnless(os.environ.get('EDITOR_INTEGRATION')=='1', 'Requer NumPy')
    def test_motion_interpolates_between_pixels(self):
        import numpy as np
        gradient = np.broadcast_to(np.arange(64, dtype=np.uint8)[None, :, None] * 4, (36, 64, 3))
        with patch('movimento.subprocess.check_output', return_value=gradient.tobytes()):
            values = [int(frame[9, 31, 0]) for frame in frames(Path('scene.png'), 32, 18, 40)]
        self.assertGreater(values[0], values[-1])
        self.assertTrue(all(0 <= a-b <= 1 for a,b in zip(values, values[1:])))

    def test_short_vertical_crop(self):
        for source in ((640,360), (1920,1080), (1080,1920)):
            w,h = crop_size(*source)
            self.assertEqual(w*16,h*9)
            self.assertLessEqual(w,source[0])
            self.assertLessEqual(h,source[1])
            self.assertEqual((w%2,h%2),(0,0))
        with patch('shorts.probe', return_value=({'width':1080,'height':1920},{},60.01)):
            with self.assertRaisesRegex(ValueError, 'até 60 segundos'):
                validate_short(Path('too-long.mp4'))

    @unittest.skipUnless(os.environ.get('EDITOR_INTEGRATION')=='1', 'Requer NVENC e FFmpeg')
    def test_short_render(self):
        source = self.folder/'source.mp4'
        command('ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x360:rate=30000/1001',
                '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','3',
                '-c:v','libx264','-preset','ultrafast','-c:a','aac',source)
        ass = self.folder/'shorts.working.ass'
        header = (ROOT/'edicao/titulos.ass').read_text(encoding='utf8').split('[Events]')[0]
        header = header.replace('PlayResX: 1920','PlayResX: 1080').replace('PlayResY: 1080','PlayResY: 1920')
        ass.write_text(header + '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
                       'Dialogue: 0,0:00:00.20,0:00:01.20,Titulo,,0,0,0,,{\\an5\\pos(540,870)}Faith\n', encoding='utf8')
        render_short(source,'Test-Short',0.25,2.25,focus_x=0.7,ass=ass)
        output = Path('exports/Test-Short.mp4')
        self.assertTrue(output.is_file())
        video,_,_ = probe(output)
        self.assertEqual((video['width'],video['height'],video['avg_frame_rate']),(1080,1920,'30000/1001'))
        validate_short(output)
        with self.assertRaisesRegex(ValueError, 'já existe'):
            render_short(source,'Test-Short',0.25,2.25)
