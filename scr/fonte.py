"""Importação dos dados públicos e download oficial do SermonAudio."""
import hashlib
import json
from html.parser import HTMLParser
import subprocess
import re
from urllib.parse import parse_qs, urlsplit

from editor import probe


def save_json(path, data):
    tmp = path.with_suffix('.working.json')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    tmp.replace(path)


def canonical(url):
    u = urlsplit(url)
    match = re.fullmatch(r'/sermons/(\d+)/?', u.path)
    if u.scheme != 'https' or u.hostname not in ('www.sermonaudio.com', 'sermonaudio.com') or not match:
        raise ValueError("Informe a URL HTTPS da pregação no SermonAudio.")
    return 'https://www.sermonaudio.com/sermons/' + match[1]


def official(url, page):
    u = urlsplit(url)
    return (u.scheme == 'https' and u.netloc == 'cloud.sermonaudio.com'
            and u.path.endswith('/' + page.rsplit('/', 1)[-1] + '.mp4')
            and parse_qs(u.query).get('download') == ['true'])


class Page(HTMLParser):
    """Extrai apenas o título, links e a linha da data da pregação."""
    def __init__(self):
        super().__init__()
        self.fields, self.links, self.parts = {}, [], {}
        self.href = ''

    def handle_starttag(self, tag, attrs):
        if tag in ('h1', 'tr', 'a'):
            self.parts[tag] = []
        if tag == 'a':
            self.href = dict(attrs).get('href') or ''

    def handle_data(self, data):
        for parts in self.parts.values():
            parts.append(data)

    def handle_endtag(self, tag):
        if tag not in self.parts:
            return
        text = ' '.join(' '.join(self.parts.pop(tag)).split())
        if tag == 'h1' and text:
            self.fields.setdefault('title', text)
        if tag == 'tr':
            self.date(text)
        if tag == 'a':
            self.link(text, self.href)

    def date(self, text):
        match = re.match(r'^(?:Data|Date|Preached|Date Preached|Recorded)\s*:?\s+(.+?\b\d{4})\b', text, re.I)
        if match:
            self.fields.setdefault('preached', match[1])

    def link(self, caption, url):
        path = urlsplit(url).path
        if caption and re.fullmatch(r'/speakers/[^/]+/?', path):
            self.fields.setdefault('preacher', caption)
        if caption and re.fullmatch(r'/broadcasters/[^/]+/?', path):
            self.fields.setdefault('church', caption)
        quality = re.search(r'(\d+)p\b', caption)
        self.links.append((int(quality[1]) if quality else 0, url))


def extract(text, page):
    parser = Page()
    if '<h1' in text.lower():
        parser.feed(text)
    else:
        # Trecho da árvore visível do navegador, após abrir Download.
        title = re.search(r'heading "(.+?)" \[level=1\]', text)
        if title:
            parser.fields['title'] = title[1]
        for row in re.findall(r'row "([^"\n]+)"', text):
            parser.date(row)
        for label, link in re.findall(r'link "([^"\n]+)":\s*- /url: (\S+)', text):
            parser.link(label, link)
    options = [(q, u) for q, u in parser.links if official(u, page)]
    return parser.fields, max(options, default=(0, None))[1]


def curl(url, *args):
    result = subprocess.run(['curl', '-q', '--proto', '=https', '--proto-redir', '=https',
                             '-fsSL', '--connect-timeout', '15', '--speed-limit', '1024',
                             '--speed-time', '60', *map(str, args), '--url', url],
                            capture_output=True, encoding='utf8', errors='replace')
    if result.returncode:
        raise ValueError(f"curl {result.returncode}: {result.stderr[-250:]}")
    return result.stdout


def remote_identity(url):
    """Não salvar URLs temporárias ou cabeçalhos sensíveis no disco."""
    info = {'id': hashlib.sha256(url.encode()).hexdigest()}
    try:
        raw = curl(url, '--head', '--max-time', 25)
    except ValueError:
        return info
    headers = {k.lower(): v.strip() for k, v in re.findall(r'^([^:\n]+):[ \t]*(.*)$',
                                                          raw.strip().split('\n\n')[-1], re.M)}
    size = headers.get('content-length', '')
    if size.isdigit():
        info['total'] = int(size)
    tag = headers.get('etag', '')
    info['validator'] = tag if tag and not tag.startswith('W/') else headers.get('last-modified')
    return info


def download(folder, url):
    target = folder/'source.mp4'
    if target.exists():
        raise ValueError("Fonte existente preservada.")
    part, state = folder/'source.part', folder/'download.local.json'
    prev = json.loads(state.read_text(encoding='utf8')) if state.exists() else {}
    identity = remote_identity(url)
    size = part.stat().st_size if part.exists() else 0
    total = identity.get('total', 0)
    resume = size and prev == identity and identity.get('validator') and size <= total
    if not resume:
        # Nunca acrescentar bytes de um objeto diferente.
        if part.exists():
            part.write_bytes(b'')
        save_json(state, identity)
    if not resume or size < total:
        args = ['-o', part, '--max-time', 3600]
        if resume:
            try:
                curl(url, *args, '-C', '-', '-H', 'If-Range: ' + identity['validator'])
            except ValueError as exc:
                if not str(exc).startswith('curl 33:'):
                    raise
                curl(url, *args)
        else:
            curl(url, *args)
    if total and part.stat().st_size != total:
        raise ValueError("Download incompleto. Execute novamente para retomar.")
    video, audio, duration = probe(part)
    if not video or not audio or duration <= 0:
        raise ValueError("Arquivo sem vídeo ou áudio utilizável.")
    part.rename(target)


def ingest(folder, url, snapshot=None, direct=None, credits_only=False):
    page = canonical(url)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder/'creditos.json'
    old = json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
    if old and old.get('source') != page:
        raise ValueError("Pasta vinculada a outra pregação.")
    existing = (folder/'source.mp4').exists()
    if existing and not old and not credits_only:
        raise ValueError("Confirme a fonte local antes de associá-la com --so-creditos.")
    fields, link = {}, None
    if snapshot is None and (folder/'pagina.local.txt').is_file() and not direct:
        snapshot = folder/'pagina.local.txt'
    if snapshot:
        fields, link = extract(snapshot.read_text(encoding='utf-8-sig'), page)
    elif not direct and not (existing and old and all(old.get(k) for k in ('title','preacher','church','preached'))):
        try:
            fields, link = extract(curl(page, '--max-time', 20, '--max-filesize', 4000000), page)
        except (OSError, ValueError):
            pass
        if not all(fields.get(k) or old.get(k) for k in ('title','preacher','church','preached')) or (not existing and not credits_only and not link):
            from fonte_browser import browser_metadata
            fields, link = browser_metadata(page, extract)
    if link is None and snapshot and not credits_only and not existing and not direct:
        raise ValueError("Confira a captura. Falta um download oficial para esta pregação.")
    credits = {**fields, **{k: v for k, v in old.items() if v}, 'source': page}
    missing = [k for k in ('title','preacher','church','preached') if not credits.get(k)]
    save_json(path, credits)
    print(credits)
    if missing:
        print("Conferir na fonte:", ', '.join(missing))
    if existing or credits_only:
        return
    link = direct or link
    if not link or not official(link, page):
        raise ValueError("Use --pagina ou --video com o link oficial de download do mesmo sermão.")
    download(folder, link)
    print(folder/'source.mp4')
