"""YouTube offline. Usa o cliente real com respostas HTTP em memória."""
from contextlib import redirect_stdout
from datetime import date, datetime
from importlib.util import find_spec
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scr"))
import youtube as yt


def ok(**data):
    return {"status": "200"}, json.dumps(data)


def status(**kwargs):
    return ok(items=[{"id": "video", "snippet": {"channelId": "chan"},
                      "status": {"privacyStatus": "private", "uploadStatus": "processed", **kwargs}}])


def page(video, **kwargs):
    return ok(items=[{"contentDetails": {"videoId": video}}], **kwargs)


def occupied(video, stamp):
    return ok(items=[{"id": video, "snippet": {"title": video}, "status": {"publishAt": stamp}}])


EMPTY = ok(items=[])
NOW = datetime.fromisoformat("2026-12-19T02:45:00Z")  # sexta em Brasília
SESSION = ({"status": "200", "location": "https://example.invalid/session"}, "")


@unittest.skipUnless(find_spec("googleapiclient") and find_spec("PIL"), "Execute no ambiente YouTube")
class YouTube(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.enterContext(patch.object(yt, "LOCAL", root))
        self.enterContext(redirect_stdout(StringIO()))
        self.movie = root / "cut.mp4"
        self.cover = root / "cut-thumbnail.jpg"
        self.movie.write_bytes(b"offline")
        self.cover.write_bytes(b"jpeg")
        self.credits = dict(preacher="John", church="Grace Church", title="Mercy",
                            preached="May 1, 2026", source="https://example.org/sermon")
        self.meta = dict(titulo="Why mercy?", descricao="A sermon.", hashtags="#Grace #Faith",
                         tags=["faith", "grace"], infantil=False, sintetico=False)
        yt.save(root / "creditos.json", self.credits)
        yt.save(root / "publicacao.local.json", self.meta)
        self.body = yt.metadata(root)

    def service(self, responses):
        from googleapiclient.discovery import build
        from googleapiclient.http import HttpMockSequence
        self.http = HttpMockSequence(responses)
        return build("youtube", "v3", http=self.http, static_discovery=True)

    def run_schedule(self, responses):
        return yt.schedule(self.service(responses), "chan", "uploads", self.movie, self.cover, self.body)

    def test_weekend_brasilia(self):
        self.assertEqual(yt.next_slot(set(), NOW).isoformat(), "2026-12-19T18:00:00-03:00")
        self.assertEqual(yt.next_slot({date(2026, 12, 19)}, NOW).weekday(), 6)
        self.assertEqual(yt.next_slot(set(), datetime.fromisoformat("2026-12-31T10:00:00Z")).date(),
                         date(2027, 1, 1))

    def test_credits_and_disclosures(self):
        for value in self.credits.values():
            self.assertIn(value, self.body["snippet"]["description"])
        self.assertTrue(self.body["snippet"]["description"].endswith("#Grace #Faith"))
        for bad in ({"tags": []}, {"infantil": "false"}, {"descricao": "é"*2501}):
            yt.save(yt.LOCAL / "publicacao.local.json", self.meta | bad)
            with self.assertRaises(ValueError):
                yt.metadata(yt.LOCAL)
        yt.save(yt.LOCAL / "creditos.json", self.credits | {"church": ""})
        yt.save(yt.LOCAL / "publicacao.local.json", self.meta)
        with self.assertRaisesRegex(ValueError, "church"):
            yt.metadata(yt.LOCAL)

    def test_pagination_and_upcoming_live(self):
        api = self.service([page("a", nextPageToken="next"), occupied("a", "2026-12-20T02:59:00Z"),
                            page("b"), occupied("b", "2026-12-21T13:00:00Z"),
                            ok(items=[{"snippet": {"scheduledStartTime": "2026-12-20T17:30:00Z"}}])])
        busy = yt.calendar(api, "uploads")
        self.assertIn("pageToken=next", self.http.request_sequence[2][0])
        self.assertEqual(yt.next_slot(busy, NOW).date(), date(2026, 12, 22))

    def test_incomplete_calendar_and_duplicate_stop_before_upload(self):
        with self.assertRaisesRegex(ValueError, "incompleta"):
            self.run_schedule([page("a"), EMPTY])
        with self.assertRaisesRegex(ValueError, "Título"):
            self.run_schedule([page("a"), ok(items=[{"id": "a", "snippet": {"title": "WHY MERCY?"}}])])
        self.assertFalse(list(yt.LOCAL.glob("chan-*.json")))

    def test_full_http_schedule_refresh_and_idempotence(self):
        confirmed = status(publishAt="2026-12-20T21:00:00Z")
        real_slot = yt.next_slot
        with patch.object(yt, "next_slot", lambda busy: real_slot(busy, NOW)):
            slot = self.run_schedule([EMPTY, EMPTY, SESSION, ok(id="video"), status(), ok(),
                                      page("new"), occupied("new", "2026-12-19T08:00:00Z"),
                                      EMPTY, status(), ok(), confirmed])
        self.assertEqual(slot.isoformat(), "2026-12-20T18:00:00-03:00")
        requests = self.http.request_sequence
        initial = json.loads(requests[2][2])["status"]
        self.assertEqual(initial["privacyStatus"], "private")
        self.assertNotIn("publishAt", initial)
        self.assertIn("thumbnails/set", requests[5][0])
        update = json.loads(requests[-2][2])["status"]
        self.assertEqual(update["publishAt"], "2026-12-20T21:00:00+00:00")
        self.assertEqual(self.run_schedule([confirmed]), slot)
        self.assertEqual([r[1] for r in self.http.request_sequence], ["GET"])
        with self.assertRaisesRegex(ValueError, "removido"):
            self.run_schedule([status()])

    def test_uncertain_upload_blocks_new_insert(self):
        with patch.object(yt, "upload", side_effect=TimeoutError), self.assertRaises(TimeoutError):
            self.run_schedule([EMPTY, EMPTY])
        with self.assertRaisesRegex(ValueError, "sem ID"):
            self.run_schedule([])
        self.assertEqual(self.http.request_sequence, [])

    def test_production_schedules_both_uploads_at_the_same_time_and_resumes(self):
        short = yt.LOCAL / 'short.mp4'
        short.write_bytes(b'short fixture')
        short_body = dict(self.body, snippet=dict(self.body['snippet'], title='Why mercy? #Shorts'))
        slot = datetime.fromisoformat('2099-12-20T18:00:00-03:00')
        confirmed = status(publishAt='2099-12-20T21:00:00Z')
        with patch.object(yt, 'next_slot', return_value=slot) as next_slot:
            api = self.service([EMPTY, EMPTY, SESSION, ok(id='long'), status(), ok(),
                                EMPTY, EMPTY, SESSION, ok(id='short'), status(),
                                EMPTY, EMPTY, status(), ok(), confirmed,
                                status(), ok(), confirmed])
            result = yt.schedule_production(api, 'chan', 'uploads', self.movie, self.cover, self.body, short, short_body)
            next_slot.assert_called_once()
        self.assertEqual(result, {'url': 'https://youtu.be/long', 'short_url': 'https://youtu.be/short',
                                  'scheduled': '20/12/2099 18:00 (Brasília)'})
        updates = [json.loads(request[2]) for request in self.http.request_sequence if request[1] == 'PUT'
                   and 'publishAt' in str(request[2])]
        self.assertEqual([(update['id'], update['status']['publishAt']) for update in updates],
                         [('long', '2099-12-20T21:00:00+00:00'), ('short', '2099-12-20T21:00:00+00:00')])
        self.assertEqual(sum('thumbnails/set' in request[0] for request in self.http.request_sequence), 1)
        api = self.service([confirmed, confirmed])
        self.assertEqual(yt.schedule_production(api, 'chan', 'uploads', self.movie, self.cover, self.body, short, short_body), result)
        self.assertEqual([request[1] for request in self.http.request_sequence], ['GET', 'GET'])

        short_journal = yt.LOCAL / f'chan-{yt.digest(short)}.json'
        pending = yt.read(short_journal)
        pending.pop('slot')
        yt.save(short_journal, dict(pending, phase='cover'))
        api = self.service([confirmed, status(), status(), ok(), confirmed])
        self.assertEqual(yt.schedule_production(api, 'chan', 'uploads', self.movie, self.cover, self.body, short, short_body), result)
        writes = [json.loads(request[2]) for request in self.http.request_sequence if request[1] != 'GET']
        self.assertEqual([write['id'] for write in writes], ['short'])

    def test_thumbnail_failure_resumes_without_reupload(self):
        from googleapiclient.errors import HttpError
        with self.assertRaises(HttpError):
            self.run_schedule([EMPTY, EMPTY, SESSION, ok(id="video"), status(), ({"status": "403"}, "{}")])
        self.assertEqual(yt.read(next(yt.LOCAL.glob("chan-*.json")))["phase"], "private")
        with patch.object(yt.clock, 'sleep'), self.assertRaisesRegex(ValueError, "não confirmou"):
            self.run_schedule([status(), ok(), EMPTY, EMPTY, status(), ok(), *[status() for _ in range(5)]])
        self.assertFalse(any("upload/youtube/v3/videos" in r[0] for r in self.http.request_sequence))

    def test_schedule_confirmation_can_be_delayed(self):
        confirmed = status(publishAt="2026-12-19T21:00:00Z")
        real_slot = yt.next_slot
        with patch.object(yt, "next_slot", lambda busy: real_slot(busy, NOW)), patch.object(yt.clock, "sleep"):
            slot = self.run_schedule([EMPTY, EMPTY, SESSION, ok(id="video"), status(), ok(),
                                      EMPTY, EMPTY, status(), ok(), status(), confirmed])
        self.assertEqual(slot.isoformat(), "2026-12-19T18:00:00-03:00")
        self.assertEqual(yt.read(next(yt.LOCAL.glob("chan-*.json")))["phase"], "confirmed")

    def test_wrong_channel(self):
        with self.assertRaisesRegex(ValueError, "canal"):
            yt.video_status(self.service([status()]), "another", "video")

    def test_initial_link_and_channel_pin(self):
        from google.oauth2.credentials import Credentials
        config = yt.LOCAL / "client.json"
        yt.save(config, {"installed": {"auth_uri": "https://accounts.google.com/o/oauth2/auth",
                                      "token_uri": "https://oauth2.googleapis.com/token",
                                      "client_id": "offline", "client_secret": "test"}})
        creds = Credentials("test", refresh_token="offline", client_id="offline",
                            client_secret="test", token_uri="https://oauth2.googleapis.com/token")
        self.enterContext(patch("google_auth_oauthlib.flow.InstalledAppFlow.run_local_server",
                                return_value=creds))
        self.enterContext(patch("googleapiclient.discovery.build"))
        self.enterContext(patch.object(Credentials, "refresh"))
        self.enterContext(patch("builtins.input", return_value="chan"))
        with patch.object(yt, "account", return_value=("chan", "Test", "uploads")):
            self.assertEqual(yt.connect(config)[1:], ("chan", "uploads"))
        with patch.object(yt, "account", return_value=("other", "Test", "uploads")), \
                self.assertRaisesRegex(ValueError, "Canal diferente"):
            yt.connect()
        self.assertEqual(yt.read(yt.LOCAL / "token.json")["channel"], "chan")

    def test_offline_package_requires_matching_jpeg_and_mp4(self):
        from PIL import Image
        base = yt.LOCAL
        exports = base / "exports"
        exports.mkdir()
        folder = base / "midia" / "tema"
        folder.mkdir(parents=True)
        yt.save(folder / "creditos.json", self.credits)
        yt.save(folder / "publicacao.local.json", self.meta)
        movie = exports / "Video.mp4"
        movie.write_bytes(b"mp4")
        cover = exports / "Video-thumbnail.jpg"
        with patch.object(yt, "ROOT", base):
            Image.new("RGB", (160, 90)).save(cover)
            with self.assertRaisesRegex(ValueError, "1920"):
                yt.package("tema", "Video")
            Image.new("RGB", (1920, 1080)).save(cover)
            self.assertEqual(yt.package("tema", "Video"), (movie, cover, self.body))
