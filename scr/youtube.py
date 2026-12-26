"""Publicação Tomoteros no canal vinculado."""
import argparse
from contextlib import contextmanager
from datetime import UTC, datetime, time, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time as clock
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local" / "youtube"
SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"


def read(path):
    if not path.is_file():
        raise ValueError(f"Arquivo ausente: {path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    tmp = path.with_suffix(".working.json")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


@contextmanager
def exclusive():
    LOCAL.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (LOCAL / "exec.lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("Outra execução do YouTube está ativa.") from exc
        yield


def brasilia():
    return ZoneInfo("America/Sao_Paulo")


def local_time(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Horário sem fuso na agenda.")
    return stamp.astimezone(brasilia())


def next_slot(busy, now=None):
    zone = brasilia()
    day = (now or datetime.now(UTC)).astimezone(zone).date() + timedelta(days=1)
    while day in busy:
        day += timedelta(days=1)
    return datetime.combine(day, time(18), zone)


def pages(method, **kwargs):
    token = None
    while True:
        page = method(maxResults=50, pageToken=token, **kwargs).execute(num_retries=3)
        yield page["items"]
        token = page.get("nextPageToken")
        if not token:
            return


def account(api):
    row, = api.channels().list(part="snippet,contentDetails", mine=True).execute()["items"]
    return row["id"], row["snippet"]["title"], row["contentDetails"]["relatedPlaylists"]["uploads"]


def connect(client=None):
    from google.auth.exceptions import RefreshError
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    path = LOCAL / "token.json"
    if client:
        config = read(client)
        app = config.get("installed", {})
        if (app.get("auth_uri") != "https://accounts.google.com/o/oauth2/auth"
                or app.get("token_uri") != "https://oauth2.googleapis.com/token" or "web" in config):
            raise ValueError("Use um cliente OAuth do tipo aplicativo para computador.")
        flow = InstalledAppFlow.from_client_config(config, [SCOPE], autogenerate_code_verifier=True)
        creds = flow.run_local_server(host="127.0.0.1", port=0, timeout_seconds=300,
                                      prompt="consent", authorization_prompt_message="Autorize no navegador.",
                                      success_message="Autorizacao recebida. Volte ao editor.")
        if not creds.refresh_token:
            raise ValueError("O Google não forneceu autorização persistente.")
    else:
        if not path.exists():
            raise ValueError("Canal desconectado. Veja docs/youtube.md e use autorizar com o JSON OAuth.")
        saved = read(path)
        creds = Credentials.from_authorized_user_info(saved["credentials"], [SCOPE])
        if not creds.valid:
            try:
                creds.refresh(Request())
            except RefreshError as exc:
                response = next((item for item in exc.args if isinstance(item, dict)), {})
                if response.get("error") == "invalid_grant":
                    raise ValueError("O Google recusou a renovação da autorização do canal. Vincule a conta novamente com o comando autorizar.") from exc
                raise
    api = build("youtube", "v3", credentials=creds, cache_discovery=False)
    channel, name, playlist = account(api)
    print(f"Canal: {name} ({channel})")
    if client:
        if input("Para vincular, digite o ID do canal exibido: ").strip() != channel:
            raise ValueError("Vínculo cancelado.")
    elif saved["channel"] != channel:
        raise ValueError("Canal diferente do autorizado.")
    save(path, {"channel": channel, "credentials": json.loads(creds.to_json())})
    return api, channel, playlist


def calendar(api, playlist, title=None, exclude=None):
    """Percorre inclusive uploads privados antigos que podem ter ganhado data."""
    from googleapiclient.errors import HttpError
    busy = set()
    for items in pages(api.playlistItems().list, part="contentDetails", playlistId=playlist):
        ids = {row["contentDetails"]["videoId"] for row in items} - {exclude}
        if not ids:
            continue
        videos = api.videos().list(part="snippet,status,liveStreamingDetails", id=",".join(ids),
                                   fields="items(id,snippet/title,status/publishAt,liveStreamingDetails/scheduledStartTime)").execute(num_retries=3)["items"]
        if {row["id"] for row in videos} != ids:
            raise ValueError("Agenda incompleta. Verifique os uploads no Studio.")
        for video in videos:
            if title and video["snippet"]["title"].strip().casefold() == title.casefold():
                raise ValueError(f"Título já existe no canal ({video['id']}). Verifique antes de reenviar.")
            for stamp in (video.get("status", {}).get("publishAt"),
                          video.get("liveStreamingDetails", {}).get("scheduledStartTime")):
                if stamp:
                    busy.add(local_time(stamp).date())
    # Transmissões futuras podem ainda não constar na lista de uploads.
    try:
        for items in pages(api.liveBroadcasts().list, part="snippet", broadcastType="all",
                           broadcastStatus="upcoming"):
            for event in items:
                stamp = event["snippet"].get("scheduledStartTime")
                if stamp:
                    busy.add(local_time(stamp).date())
    except HttpError as exc:
        reasons = {e.get("reason") for e in exc.error_details if isinstance(e, dict)}
        if exc.resp.status != 403 or reasons != {"liveStreamingNotEnabled"}:
            raise
    return busy


def field(obj, key):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip() or any(c in value for c in "<>"):
        raise ValueError(f"Confira o campo {key}.")
    return value.strip()


def metadata(folder, *, require_credits=True):
    data = read(folder / "publicacao.local.json")
    credits = read(folder / "creditos.json")
    title = field(data, "titulo")
    tags = data.get("tags")
    if not isinstance(tags, list) or not tags or any(
            not isinstance(t, str) or not t.strip() or re.search(r"[,<>]", t) for t in tags):
        raise ValueError("Use uma lista de tags.")
    tags = [t.strip() for t in tags]
    hashtags = field(data, "hashtags")
    if not all(re.fullmatch(r"#\w+", h) for h in hashtags.split()):
        raise ValueError("Separe as hashtags por espaços.")
    lines = [field(data, "descricao"), ""]
    for label, key in [("Preacher", "preacher"), ("Church", "church"), ("Original sermon", "title"),
                       ("Preached", "preached"), ("Full sermon", "source")]:
        if not require_credits and not str(credits.get(key) or '').strip():
            continue
        value = field(credits, key)
        if key == "source" and not re.fullmatch(r"https?://[^\s]+", value):
            raise ValueError("Confira a URL pública da pregação.")
        lines.append(f"{label} — {value}")
    description = "\n".join([*lines, "", hashtags])
    if len(title) > 100 or len(description.encode()) > 5000 or len(",".join(tags)) + 2*sum(" " in t for t in tags) > 500:
        raise ValueError("Confira os limites de título, descrição e tags do YouTube.")
    if any(type(data.get(k)) is not bool for k in ("infantil", "sintetico")):
        raise ValueError("Informe infantil e sintetico como true ou false conforme a edição.")
    return {"snippet": {"title": title, "description": description, "tags": tags,
                        "categoryId": "27", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": data["infantil"],
                       "containsSyntheticMedia": data["sintetico"]}}


def write_metadata_files(destination,result):
    destination.mkdir(parents=True,exist_ok=True)
    save(destination/"metadados.json",result)
    for name,text in (("titulo",result["titulo"]),("descricao",result["descricao"]),
                      ("tags",", ".join(result["tags"])),("hashtags",result.get("hashtags",""))):
        path=destination/f"{name}.txt"
        temporary=path.with_suffix(".working.txt")
        temporary.write_text(text+"\n",encoding="utf8")
        temporary.replace(path)


def write_metadata_bundle(folder, destination, *, require_credits=False):
    """Save the complete metadata and copy-ready text for the video."""
    body=metadata(folder,require_credits=require_credits)
    source=read(folder/"publicacao.local.json")
    snippet=body["snippet"]
    result={"titulo":snippet["title"],"descricao":snippet["description"],"tags":snippet["tags"],
            "hashtags":source["hashtags"],"creditos":read(folder/"creditos.json"),
            "infantil":source["infantil"],"sintetico":source["sintetico"]}
    publication=folder/"publication-result.local.json"
    if publication.is_file():
        result["publicacao"]=read(publication)
    write_metadata_files(destination,result)
    return body


def package(key, name):
    from PIL import Image
    if not all(re.fullmatch(r"[A-Za-z0-9_-]+", x) for x in (key, name)):
        raise ValueError("Use apenas letras ASCII, números, hífen e sublinhado.")
    folder = ROOT / "midia" / key
    movie = ROOT / "exports" / f"{name}.mp4"
    cover = ROOT / "thumbnails" / f"{name}-thumbnail.jpg"
    if not cover.is_file():
        cover = movie.with_name(f"{name}-thumbnail.jpg")  # compatibility for unmigrated local packages
    body = write_metadata_bundle(folder,ROOT/"metadados"/name,require_credits=True)
    if cover.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Capa acima de 2 MiB.")
    with Image.open(cover) as img:
        if img.format != "JPEG" or img.size != (1920, 1080):
            raise ValueError("A capa deve ser JPEG 1920×1080.")
        img.load()
    if not movie.stat().st_size:
        raise ValueError("MP4 vazio.")
    return movie, cover, body


def publication_approval(folder):
    review_path=folder/'review.local.json'
    if not review_path.is_file() or read(review_path).get('decision')!='approved':
        raise ValueError('A edição requer revisão editorial aprovada.')


def upload(api, movie, body):
    from googleapiclient.http import MediaFileUpload
    media = MediaFileUpload(str(movie), mimetype="video/mp4", chunksize=8*1024*1024, resumable=True)
    request = api.videos().insert(part="snippet,status", body=body, media_body=media)
    result = None
    while result is None:
        _, result = request.next_chunk(num_retries=3)
    return result["id"]


def video_status(api, channel, video):
    items = api.videos().list(part="snippet,status", id=video).execute(num_retries=3)["items"]
    if len(items) != 1 or items[0]["snippet"]["channelId"] != channel:
        raise ValueError("Vídeo não localizado no canal vinculado.")
    return items[0]["status"]


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def prepare_upload(api, channel, playlist, movie, cover, body):
    from googleapiclient.http import MediaFileUpload

    key = digest(movie)
    journal = LOCAL / f"{channel}-{key}.json"
    signature = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    if cover is not None:
        signature += digest(cover)
    title = body["snippet"]["title"]
    if journal.exists():
        state = read(journal)
        if not state.get("id"):
            raise ValueError("Upload anterior sem ID confirmado. Confira o Studio e docs/youtube.md.")
        if state["package"] != signature:
            raise ValueError("Metadados ou capa mudaram após o envio. Confira o vídeo no Studio.")
    else:
        calendar(api, playlist, title)
        state = {"package": signature, "title": title, "phase": "upload"}
        save(journal, state)
        state.update(id=upload(api, movie, body), phase="private")
        save(journal, state)
    video = state["id"]
    print(f"https://youtu.be/{video}")
    for attempt in range(61):
        status = video_status(api, channel, video)
        if status["privacyStatus"] != "private":
            raise ValueError("Visibilidade alterada. Confira o Studio. Nenhum novo envio.")
        if status.get("publishAt"):
            if state.get("slot") and local_time(status["publishAt"]) == local_time(state["slot"]):
                state["phase"] = "confirmed"
                save(journal, state)
                return journal, state
            raise ValueError("Já existe outro agendamento para este vídeo.")
        if state["phase"] in {"confirmed", "scheduling"}:
            raise ValueError("Agendamento anterior removido ou incerto. Confira o Studio.")
        if status["uploadStatus"] == "processed":
            break
        if status["uploadStatus"] != "uploaded" or attempt == 60:
            raise ValueError("Processamento pendente ou recusado. Confira o Studio antes de retomar.")
        clock.sleep(10)

    if state["phase"] == "private":
        if cover is not None:
            api.thumbnails().set(videoId=video, media_body=MediaFileUpload(
                str(cover), mimetype="image/jpeg")).execute(num_retries=3)
        state["phase"] = "cover"
        save(journal, state)
    return journal, state


def confirm_schedule(api, channel, playlist, journal, state, body, slot=None):
    video = state["id"]
    if state["phase"] == "confirmed":
        confirmed = local_time(state["slot"])
        if slot is not None and confirmed != slot:
            raise ValueError("O Short já está agendado em outro horário. Confira o Studio.")
        return confirmed
    if slot is None:
        slot = next_slot(calendar(api, playlist, state["title"], video))
    elif slot <= datetime.now(UTC):
        raise ValueError("O horário do vídeo principal passou. Confira o Short no Studio.")
    current = video_status(api, channel, video)
    if current["privacyStatus"] != "private" or current.get("publishAt"):
        raise ValueError("O vídeo mudou durante a consulta da agenda. Confira o Studio.")
    state.update(phase="scheduling", slot=slot.astimezone(UTC).isoformat())
    save(journal, state)
    writable = {k: current[k] for k in ("license", "embeddable", "publicStatsViewable") if k in current}
    writable.update(body["status"], publishAt=state["slot"])
    api.videos().update(part="status", body={"id": video, "status": writable}).execute()
    # O status pode levar alguns segundos para refletir a atualização.
    for attempt in range(5):
        verified = video_status(api, channel, video)
        if verified["privacyStatus"] != "private" or verified.get("publishAt"):
            break
        if attempt < 4:
            clock.sleep(2 ** attempt)
    if (verified["privacyStatus"] != "private" or not verified.get("publishAt")
            or local_time(verified["publishAt"]) != slot):
        raise ValueError("O YouTube não confirmou a programação. Confira o Studio.")
    state["phase"] = "confirmed"
    save(journal, state)
    return slot


def schedule(api, channel, playlist, movie, cover, body):
    journal, state = prepare_upload(api, channel, playlist, movie, cover, body)
    return confirm_schedule(api, channel, playlist, journal, state, body)


def short_package(folder, name, long_body):
    from shorts import validate_short

    items = read(folder / "shorts-result.local.json")
    movie = ROOT / "shorts" / f"{name}-Short-01.mp4"
    if len(items) != 1 or items[0].get("path") != movie.relative_to(ROOT).as_posix():
        raise ValueError("Confira o Short final associado à produção.")
    fingerprint=items[0].get('artifact_sha256')
    if fingerprint:
        if digest(movie)!=fingerprint:
            raise ValueError('O arquivo do Short mudou depois da validação. Faça nova revisão antes de enviar.')
    else:
        validate_short(movie)
    title = field(items[0], "title")[:92].rstrip()
    description = long_body["snippet"]["description"] + " #Shorts"
    if len(description.encode()) > 5000:
        raise ValueError("Confira o limite da descrição do Short no YouTube.")
    return movie, {"snippet": dict(long_body["snippet"], title=f"{title} #Shorts", description=description),
                   "status": dict(long_body["status"])}


def schedule_production(api, channel, playlist, movie, cover, body, short_movie, short_body):
    long_journal, long_state = prepare_upload(api, channel, playlist, movie, cover, body)
    short_journal, short_state = prepare_upload(api, channel, playlist, short_movie, None, short_body)
    if short_state["phase"] == "confirmed" and (long_state["phase"] != "confirmed"
            or local_time(short_state["slot"]) != local_time(long_state["slot"])):
        raise ValueError("O Short já tem uma programação divergente. Confira o Studio.")
    slot = confirm_schedule(api, channel, playlist, long_journal, long_state, body)
    confirm_schedule(api, channel, playlist, short_journal, short_state, short_body, slot)
    return {"url": f"https://youtu.be/{long_state['id']}", "short_url": f"https://youtu.be/{short_state['id']}",
            "scheduled": f"{slot:%d/%m/%Y %H:%M} (Brasília)"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("autorizar").add_argument("client", type=Path)
    actions.add_parser("agenda")
    for action in ("prever", "agendar", "agendar-producao"):
        cmd = actions.add_parser(action)
        cmd.add_argument("pasta")
        cmd.add_argument("nome")
    args = parser.parse_args()
    if args.action in ("prever", "agendar", "agendar-producao"):
        folder = ROOT / "midia" / args.pasta
        movie, cover, body = package(args.pasta, args.nome)
        if args.action == "prever":
            print(json.dumps(body, ensure_ascii=False, indent=2))
            return
        publication_approval(folder)
        from editor import validate
        if args.action == "agendar-producao":
            qa_path=folder/"validacao.local.json"
            qa=read(qa_path) if qa_path.is_file() else {}
            fingerprint=qa.get("video",{}).get("artifact_sha256") if qa.get("status")=="passed" else None
            if fingerprint:
                if digest(movie)!=fingerprint:
                    raise ValueError('O vídeo principal mudou depois da validação. Faça nova revisão antes de enviar.')
            else:
                validate(movie)
            short_movie, short_body = short_package(folder, args.nome, body)
        else:
            validate(movie)
    with exclusive():
        api, channel, playlist = connect(getattr(args, "client", None))
        if args.action == "agenda":
            slot = next_slot(calendar(api, playlist))
            print(f"Próxima vaga: {slot:%d/%m/%Y %H:%M} (Brasília)")
        elif args.action == "agendar":
            slot = schedule(api, channel, playlist, movie, cover, body)
            print(f"Agendamento confirmado: {slot:%d/%m/%Y %H:%M} (Brasília)")
        elif args.action == "agendar-producao":
            result = schedule_production(api, channel, playlist, movie, cover, body, short_movie, short_body)
            print("Produção agendada: " + json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    if os.name != "nt":
        os.umask(0o077)
    try:
        main()
    except (ValueError, FileNotFoundError) as exc:
        sys.exit(str(exc))
    except Exception as exc:
        # URLs de upload e respostas OAuth podem conter segredos.
        code = getattr(getattr(exc, "resp", None), "status", "")
        sys.exit(f"Falha {type(exc).__name__} {code}. Confira docs/youtube.md e o Studio antes de retomar.")
