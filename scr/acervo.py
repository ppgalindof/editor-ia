"""Catálogo incremental de imagens locais. Nenhum upload ou exclusão."""
import hashlib
import json
from pathlib import Path
import subprocess

from fonte import save_json


def fingerprint(path):
    # dHash de luminância para reconhecer recompressões e redimensionamentos.
    pixels = subprocess.run(['ffmpeg','-v','error','-i',str(path),'-vf','scale=9:8:flags=area',
                             '-frames:v','1','-pix_fmt','gray','-f','rawvideo','-'],
                            capture_output=True, check=False)
    if pixels.returncode or len(pixels.stdout) != 72:
        raise ValueError(f"Não foi possível ler {path}")
    values = pixels.stdout
    bits = ''.join('1' if values[i] > values[i+1] else '0' for i in range(72) if i%9 != 8)
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), dhash=int(bits, 2))


def catalog(folder, term='', limit=12):
    cache = Path('.local/acervo.json')
    cache.parent.mkdir(exist_ok=True)
    old = json.loads(cache.read_text(encoding='utf8')) if cache.exists() else {}
    items = {}
    for pattern in ('midia/*', 'midia/*/*', 'referencias-visuais/*', 'thumbnails/*-thumbnail.jpg'):
        for path in Path('.').glob(pattern):
            if path.suffix.lower() not in ('.jpg','.png','.jpeg','.webp') or '.working.' in path.name:
                continue
            if not path.is_file() or path.name.startswith('thumbnail-160'):
                continue
            key = path.as_posix()
            stamp = [path.stat().st_size, path.stat().st_mtime_ns]
            if old.get(key, {}).get('stamp') == stamp:
                items[key] = old[key]
            else:
                items[key] = dict(stamp=stamp, **fingerprint(path))
    save_json(cache, items)
    print(len(items), "imagens catalogadas.")
    found = []
    for key, info in items.items():
        if term:
            if term.casefold() in key.casefold():
                found.append(key)
            continue
        if Path(key).parent != folder:
            continue
        for other, entry in items.items():
            if Path(other).parent == folder:
                continue
            distance = (info['dhash'] ^ entry['dhash']).bit_count()
            if info['sha256'] == entry['sha256']:
                found.append(f"Idêntica: {key} = {other}")
            elif distance <= 6:
                found.append(f"Revisar ({distance}/64): {key} ~ {other}")
    for row in sorted(found)[:limit]:
        print(row)
    if len(found) > limit:
        print(f"+{len(found)-limit} resultados. Refine a busca ou aumente --limite.")
    return found
