"""Assistente local para cortes Tomoteros. Use ./scr/editor.ps1 --help."""
import argparse
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


def command(*args):
    try:
        result = subprocess.run(list(map(str, args)), capture_output=True,
                                encoding="utf-8", errors="replace")
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Executável não encontrado: {args[0]}. Confira a instalação e o PATH.") from exc
    if result.returncode:
        raise ValueError(result.stderr[-600:] or f"Erro em {args[0]}")
    return result.stdout


def probe(path):
    data = json.loads(command("ffprobe", "-v", "error", "-show_streams",
                              "-show_format", "-of", "json", path))
    def stream(kind):
        return next((s for s in data["streams"] if s["codec_type"] == kind), {})
    return stream("video"), stream("audio"), float(data["format"]["duration"])


def transcribe(folder, model, cpu):
    import hashlib
    from importlib.metadata import version
    source = folder / "source.mp4"
    target = folder / "transcript.jsonl"
    record = folder / 'transcript.local.json'
    if not source.is_file():
        raise ValueError(f"Falta {source}")
    stamp = [source.stat().st_size, source.stat().st_mtime_ns]
    if target.exists():
        if record.exists():
            saved=json.loads(record.read_text(encoding='utf8'))
            if saved['source'] != stamp:
                raise ValueError("A gravação mudou. Verifique a transcrição ou use uma nova pasta.")
            if saved.get('model') and saved['model']!=model:
                raise ValueError("Modelo de transcrição diferente. Preserve a versão e use uma nova pasta.")
            if saved.get('source_sha256'):
                with source.open('rb') as handle:
                    if hashlib.file_digest(handle,'sha256').hexdigest()!=saved['source_sha256']:
                        raise ValueError("Hash da fonte mudou. Preserve a transcrição e verifique a gravação.")
        if not target.stat().st_size:
            raise ValueError("Transcrição vazia. Confira o arquivo antes de continuar.")
        print("Transcrição existente preservada.")
        return
    from faster_whisper import WhisperModel
    engine = WhisperModel(model, device="cpu" if cpu else "cuda",
                          compute_type="int8" if cpu else "float16", local_files_only=True)
    segments, _ = engine.transcribe(str(source), language="en", word_timestamps=True)
    tmp = target.with_suffix(".working.jsonl")
    with tmp.open("w", encoding="utf8") as f:
        for s in segments:
            if s.words:
                f.write(json.dumps([[round(w.start, 3), round(w.end, 3), w.word]
                                    for w in s.words], ensure_ascii=False) + "\n")
    if not tmp.stat().st_size:
        raise ValueError("Sem fala detectada.")
    from fonte import save_json
    with source.open('rb') as handle:
        source_sha=hashlib.file_digest(handle,'sha256').hexdigest()
    save_json(record, dict(source=stamp, source_sha256=source_sha, model=model, cpu=cpu,
                           whisper_version=version('faster-whisper'),language='en',word_timestamps=True))
    tmp.replace(target)
    print(target)


def transcript(folder):
    with (folder / "transcript.jsonl").open(encoding="utf-8-sig") as f:
        return [row for line in f if line.strip() and (row := json.loads(line))]


def blocks(rows, span=60):
    """Um marcador por bloco. Cada palavra aparece exatamente uma vez."""
    start, words = 0, []
    for row in rows:
        for a, _, word in row:
            if words and a >= start + span:
                yield start, "".join(words).strip()
                words = []
            if not words:
                start = int(a // span) * span
            words.append(word)
    if words:
        yield start, "".join(words).strip()


def reading(rows, start=0, end=math.inf):
    return "\n".join(f"[{a}] {line}" for a, line in blocks(rows) if start <= a < end)


def matches(rows, phrase):
    """Busca literal ignorando pontuação e quebras entre segmentos do Whisper."""
    words = [w for row in rows for w in row]
    parts, indices = [], []
    for index, (_, _, word) in enumerate(words):
        bits = re.findall(r"\w+", word.casefold())
        parts.extend(bits)
        indices.extend([index] * len(bits))
    query = re.findall(r"\w+", phrase.casefold())
    if not query:
        raise ValueError("Informe palavras para buscar.")
    for i in range(len(parts)-len(query)+1):
        if parts[i:i+len(query)] == query:
            first, last = indices[i], indices[i+len(query)-1]
            context = "".join(w[2] for w in words[max(0,first-5):last+6]).strip()
            yield f"{words[first][0]:g}-{words[last][1]:g} {context}"


def timecode(seconds):
    ms = round(seconds * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def srt(rows):
    return "\n".join(f"{i}\n{timecode(row[0][0])} --> {timecode(row[-1][1])}\n"
                     f"{''.join(w[2] for w in row).strip()}\n" for i, row in enumerate(rows, 1))


def validate(file, expected=None, aspect=(16, 9)):
    v, a, duration = probe(file)
    x, y = aspect
    flags = {
        "H264 High": (v.get("codec_name"), v.get("profile")) == ("h264", "High"),
        "4:2:0": v.get("pix_fmt") == "yuv420p",
        "Rec.709": all(v.get(k) == "bt709" for k in ("color_space", "color_transfer", "color_primaries")),
        f"{x}:{y}": v.get("display_aspect_ratio") == f"{x}:{y}" or v.get("width",0)*y == v.get("height",1)*x,
        "AAC LC": (a.get("codec_name"), a.get("profile")) == ("aac", "LC"),
        "estéreo 48 kHz": a.get("sample_rate") == "48000" and a.get("channels") == 2,
        "duração A/V": abs(float(a.get("duration", -1)) - float(v.get("duration", -2))) < .15,
    }
    if expected:
        flags["plano"] = (int(v.get("nb_frames", -1)) == sum(c["frames"] for c in expected["cuts"])
                          and Fraction(v["avg_frame_rate"]) == Fraction(expected["fps"]))
        if "width" in expected and "height" in expected:
            flags["resolução"] = (v.get("width"), v.get("height")) == (expected["width"], expected["height"])
    with file.open("rb") as f:
        while header := f.read(8):
            size, box = int.from_bytes(header[:4]), header[4:]
            if box in (b"moov", b"mdat") or size < 8:
                break
            f.seek(size - 8, 1)
        flags["Fast Start"] = header[4:] == b"moov"
    # FFmpeg grava o relatório em stderr. Expor apenas o resumo final.
    p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-xerror",
                        "-i", str(file), "-map", "0:v:0", "-vf",
                        "select='not(eq(interlace_type,PROGRESSIVE))',showinfo", "-vsync", "0",
                        "-f", "null", "-", "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, encoding="utf8", errors="replace")
    if p.returncode or "Summary:" not in p.stderr:
        raise ValueError(p.stderr[-600:])
    flags["progressivo"] = not re.search(r"Parsed_showinfo.*?\bn:\s*\d+", p.stderr)
    report = p.stderr.rsplit("Summary:", 1)[1]
    print(f"{duration:.2f}s {v.get('width')}x{v.get('height')} {v.get('avg_frame_rate')} fps",
          " ".join(re.findall(r"(?:I|Peak):\s*\S+ \S+", report)))
    failed = [k for k, ok in flags.items() if not ok]
    if failed:
        raise ValueError("Revisar " + ", ".join(failed))
    print("Decodificação integral e perfil OK.")
    levels = dict(re.findall(r"(I|Peak):\s*([-+]?\d+(?:\.\d+)?)\s*\S+", report))
    return {'duration_seconds':duration,'width':v.get('width'),'height':v.get('height'),
            'fps':v.get('avg_frame_rate'),'video_codec':v.get('codec_name'),'audio_codec':a.get('codec_name'),
            'integrated_lufs':float(levels['I']) if 'I' in levels else None,
            'peak_dbfs':float(levels['Peak']) if 'Peak' in levels else None,'checks':flags}


def preview(file, times, destination):
    if not 1 <= len(times) <= 16 or min(times) < 0:
        raise ValueError("Indique de 1 a 16 tempos em segundos.")
    video, _, _ = probe(file)
    width,height = (180,320) if video.get('height',0)>video.get('width',0) else (320,180)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        for i, at in enumerate(times):
            frame = Path(tmp) / f"{i:02}.png"
            command("ffmpeg", "-v", "error", "-ss", at, "-i", file, "-frames:v", 1,
                    "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2", frame)
            if not frame.exists():
                raise ValueError(f"Sem quadro em {at}s")
        cols = min(4, math.ceil(math.sqrt(len(times))))
        command("ffmpeg", "-v", "error", "-y", "-i", Path(tmp) / "%02d.png",
                "-vf", f"tile={cols}x{math.ceil(len(times)/cols)}:padding=2",
                "-frames:v", 1, "-q:v", 2, destination)
    print(destination, *times)


def resume(folder, args):
    from acervo import catalog
    from fonte import ingest
    from montagem_canal import build
    source = folder/'source.mp4'
    credits = folder/'creditos.json'
    page = args.url
    if not page and credits.exists():
        page = json.loads(credits.read_text(encoding='utf-8-sig')).get('source')
    if not source.exists() or args.url or args.pagina:
        if not page:
            raise ValueError("Informe --url ou coloque a gravação em source.mp4.")
        ingest(folder, page, args.pagina, args.video)
    transcribe(folder, args.modelo, args.cpu)
    if not (folder/'plano.txt').exists():
        print("Pronto para a seleção editorial. Use ler e escreva plano.txt.")
        return
    catalog(folder)
    checkpoint = folder/'progresso.local.json'
    state = json.loads(checkpoint.read_text(encoding='utf8')) if checkpoint.exists() else {}
    name = args.nome or state.get('name')
    if not name:
        build(folder)
        print("Confira o plano e indique --nome para iniciar o render.")
        return
    if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
        raise ValueError("Nome inválido.")
    target = Path('exports') / f'{name}.mp4'
    if target.exists():
        if (state.get('name') == name and state.get('status') == 'validado'
            and state.get('size') == target.stat().st_size and state.get('mtime') == target.stat().st_mtime_ns):
            print(f"{target} já validado. Para mudanças, use outro --nome.")
            return
        raise ValueError("MP4 existente preservado. Valide manualmente ou escolha outro --nome.")
    build(folder, name, args.recodificar or (state.get('name') == name and state.get('reencode', False)))


def main():
    os.chdir(Path(__file__).resolve().parents[1])
    p = argparse.ArgumentParser()
    p.add_argument("pasta", help="nome da subpasta em midia/")
    actions = p.add_subparsers(dest="action", required=True)
    actions.add_parser("estado")
    actions.add_parser("srt")
    ac = actions.add_parser("acervo")
    ac.add_argument("termo", nargs="?", default="")
    ac.add_argument("--limite", type=int, default=12)
    dl = actions.add_parser("baixar")
    dl.add_argument("url")
    dl.add_argument("--so-creditos", action="store_true")
    resume_parser = actions.add_parser("retomar")
    resume_parser.add_argument("--url")
    resume_parser.add_argument("--nome")
    resume_parser.add_argument("--recodificar", action="store_true")
    for q in (dl, resume_parser):
        q.add_argument("--pagina", type=Path)
        q.add_argument("--video")
    tr = actions.add_parser("transcrever")
    for q in (tr, resume_parser):
        q.add_argument("--modelo", default="base")
        q.add_argument("--cpu", action="store_true")
    for name in ("ler", "tempos"):
        q = actions.add_parser(name)
        q.add_argument("inicio", type=int if name == "ler" else float, nargs="?", default=0)
        q.add_argument("fim", type=int if name == "ler" else float, nargs="?", default=None)
    search = actions.add_parser("buscar")
    search.add_argument("texto")
    search.add_argument("--pagina", type=int, default=1)
    actions.add_parser("plano")
    render = actions.add_parser("render")
    render.add_argument("nome")
    render.add_argument("--recodificar", action="store_true")
    actions.add_parser("validar").add_argument("arquivo", type=Path)
    short = actions.add_parser("shorts", help="cria um Short vertical local de até 60 segundos")
    short.add_argument("arquivo", type=Path)
    short.add_argument("inicio", type=float)
    short.add_argument("fim", type=float)
    short.add_argument("nome")
    short.add_argument("--foco-x", type=float, default=0.5)
    short.add_argument("--foco-y", type=float, default=0.5)
    short.add_argument("--ass", type=Path)
    actions.add_parser("validar-short").add_argument("arquivo", type=Path)
    pr = actions.add_parser("previa")
    pr.add_argument("arquivo", type=Path)
    pr.add_argument("segundos", type=float, nargs="+")
    args = p.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.pasta):
        p.error("Use um identificador simples.")
    folder = Path("midia") / args.pasta
    if args.action == "baixar":
        from fonte import ingest
        ingest(folder, args.url, args.pagina, args.video, args.so_creditos)
    elif args.action == "retomar":
        resume(folder, args)
    elif args.action == "acervo":
        from acervo import catalog
        catalog(folder, args.termo, args.limite)
    elif args.action == "srt":
        path = folder/'source.en.srt'
        data = srt(transcript(folder))
        if path.exists() and path.read_text(encoding='utf-8-sig') != data:
            raise ValueError("SRT diferente já existe. Preserve sua revisão.")
        if not path.exists():
            path.write_text(data, encoding='utf8')
        print(path)
    elif args.action == "estado":
        checkpoint = folder/'progresso.local.json'
        if checkpoint.exists():
            print(json.loads(checkpoint.read_text(encoding='utf8')))
        for name in ("source.mp4", "transcript.jsonl", "plano.txt", "creditos.json", "YouTube.md"):
            print(name, "OK" if (folder/name).is_file() else "-")
        if (folder/"source.mp4").exists():
            v, _, sec = probe(folder/"source.mp4")
            print(f"{sec:.1f}s {v['width']}x{v['height']} {v['avg_frame_rate']} fps")
        print("Capas recentes:", ", ".join(x.stem.removesuffix("-thumbnail") for x in sorted(
            Path("thumbnails").glob("*-thumbnail.jpg"), key=lambda f: -f.stat().st_mtime)[:5]))
        for item in sorted(Path("midia").glob("*/source.mp4"), key=lambda f: -f.stat().st_mtime)[:5]:
            images = sorted(p.name for p in item.parent.iterdir()
                            if p.suffix.lower() in (".png", ".jpg", ".jpeg") and ".working." not in p.name)
            if images:
                print(item.parent.name, ", ".join(images[:16]))
    elif args.action == "transcrever":
        transcribe(folder, args.modelo, args.cpu)
    elif args.action in ("ler", "tempos", "buscar"):
        rows = transcript(folder)
        if args.action == "ler":
            if args.inicio % 60 or (args.fim is not None and args.fim % 60):
                p.error("Blocos de 60s. Use múltiplos de 60 ou 'tempos' para recorte preciso.")
            print(reading(rows, args.inicio, math.inf if args.fim is None else args.fim))
        elif args.action == "buscar":
            hits = list(matches(rows, args.texto))
            start = (max(1, args.pagina)-1)*12
            print(*hits[start:start+12], sep="\n")
            print(f"{len(hits)} ocorrências.", f"Próxima: --pagina {args.pagina+1}" if len(hits)>start+12 else "")
        else:
            end = args.inicio + 15 if args.fim is None else args.fim
            if not 0 < end - args.inicio <= 90:
                p.error("Selecione até 90 segundos por consulta.")
            for row in rows:
                words = [w for w in row if args.inicio <= w[0] < end]
                if words:
                    print(" ".join(f"{a:g}:{w.strip()}" for a, _, w in words), f"/{words[-1][1]:g}")
    elif args.action in ("plano", "render"):
        from montagem_canal import build
        build(folder, getattr(args, "nome", None), getattr(args, "recodificar", False))
    elif args.action == "validar":
        edit = folder / "render" / (args.arquivo.stem + ".json")
        if not edit.exists():
            edit = folder / "edit.json"
        validate(args.arquivo, json.loads(edit.read_text(encoding="utf8")) if edit.exists() else None)
    elif args.action == "shorts":
        from shorts import render_short
        render_short(args.arquivo, args.nome, args.inicio, args.fim, args.foco_x, args.foco_y, args.ass)
    elif args.action == "validar-short":
        from shorts import validate_short
        validate_short(args.arquivo)
    elif args.action == "previa":
        preview(args.arquivo, args.segundos, folder/"previa.working.jpg")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        sys.exit(str(exc))
