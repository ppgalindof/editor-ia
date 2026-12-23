"""Testes locais sem rede. Com tiktoken disponível, --medir compara as leituras."""
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scr'))

from editor import matches, reading, srt, transcript
from montagem_canal import parse


class EditorTest(unittest.TestCase):
    rows = [[[58, 59, " Our"], [59, 60, " Father,"]], [],
            [[60, 61, " which"], [61, 62, " art"]], [[180, 181, " holy."]]]

    def test_pages(self):
        self.assertEqual(reading(self.rows), "[0] Our Father,\n[60] which art\n[180] holy.")
        self.assertEqual(reading(self.rows, 60, 120), "[60] which art")

    def test_phrase_across_segments(self):
        found = list(matches(self.rows, "father WHICH"))
        self.assertEqual(found, ["59-61 Our Father, which art holy."])
        self.assertEqual(list(matches(self.rows, "fatherhood")), [])

    def test_plan(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            plan = folder / "plano.txt"
            (folder / "light.png").touch()
            data = "> 1 8 Context\n@ 2 5 light.png\n+ 1 7 70 WORD | 2 Our | 4 *Father"
            plan.write_text(data, encoding="utf8")
            cuts, cards, plates = parse(folder, 10)
            self.assertEqual((cuts[0][:2], cards[0][0][3][-1], plates[0][-1]),
                             ((1, 8), (4, "*Father"), "light.png"))
            for bad in ["@ 7 9 light.png", "+ 2 5 60 | 6 End", "@ 3 6 missing.png", "> 2 12 End"]:
                plan.write_text(data + "\n" + bad, encoding="utf8")
                with self.assertRaises(ValueError):
                    parse(folder, 10)

    def test_plan_25_fps_events_at_cut_boundary(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "light.png").touch()
            plan = folder / "plano.txt"
            plan.write_text("> 1.001 5.019 Context\n@ 2 5.019 light.png", encoding="utf8")
            cuts, _, _ = parse(folder, 10, 25)
            self.assertEqual(cuts[0][:2], (1.0, 5.0))
            plan.write_text("> 1.001 5.019 Context\n@ 2 5.05 light.png", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "evento fora do corte"):
                parse(folder, 10, 25)

    def test_local_transcripts(self):
        for file in Path("midia").glob("*/transcript.jsonl"):
            with self.subTest(file=file):
                rows = transcript(file.parent)
                words = "".join(w[2] for row in rows for w in row).split()
                pages = [reading(rows, t, t+1200) for t in range(0, int(rows[-1][-1][0])+1, 1200)]
                compact = "\n".join(p for p in pages if p)
                self.assertEqual(compact, reading(rows))
                self.assertEqual(re.sub(r"(?m)^\[\d+\] ", "", compact).split(), words)
                if measure:
                    import tiktoken
                    enc = tiktoken.get_encoding("o200k_base")
                    print(file.parent.name, len(words), "palavras. Tokens JSONL, SRT, blocos:",
                          *(len(enc.encode_ordinary(s)) for s in
                            (file.read_text(encoding="utf8"), srt(rows), compact)))

    def test_against_previous_edit(self):
        folder = Path("midia/hallowed-be-thy-name")
        if not all((folder/f).is_file() for f in ("plano.txt", "edit.json", "source.mp4")):
            self.skipTest("Sem a edição local de referência")
        data = json.loads((folder/"edit.json").read_text(encoding="utf8"))
        cuts, cards, images = parse(folder, 3052.1)
        self.assertEqual([(a, b, title) for a, b, title in cuts],
                         [(c["source_in"], c["source_out"], c["title"]) for c in data["cuts"]])
        self.assertEqual(sum(round((b-a)*30) for a,b,_ in cuts), 17756)
        self.assertEqual(sum(map(len,cards)), 27)
        self.assertEqual([[i,a,b,Path(name).stem] for i,a,b,name in images], data["illustrations"])


measure = "--medir" in sys.argv
if __name__ == "__main__":
    if measure:
        sys.argv.remove("--medir")
    unittest.main()
