"""Acervo local autorizado, com identificação estável e histórico de uso."""
from pathlib import Path
from datetime import UTC, datetime
from contextlib import contextmanager
import json
import hashlib
import re
import sqlite3

from acervo import fingerprint
from editor import command


@contextmanager
def connect(root):
    path = Path(root)/'.local/acervo.sqlite3'
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=15)
    db.row_factory=sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS assets (
        id TEXT PRIMARY KEY, path TEXT NOT NULL, sha256 TEXT NOT NULL UNIQUE, dhash TEXT NOT NULL,
        title TEXT NOT NULL, author TEXT NOT NULL, source_url TEXT NOT NULL, evidence_url TEXT NOT NULL,
        license TEXT NOT NULL, attribution TEXT NOT NULL, restrictions TEXT NOT NULL,
        approved INTEGER NOT NULL, tags TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL,
        checked_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS usage (asset_id TEXT NOT NULL, job TEXT NOT NULL, used_at TEXT NOT NULL,
        PRIMARY KEY(asset_id,job), FOREIGN KEY(asset_id) REFERENCES assets(id));''')
    try:
        db.execute('CREATE VIRTUAL TABLE IF NOT EXISTS asset_search USING fts5(id UNINDEXED,title,author,tags)')
    except sqlite3.OperationalError:
        pass
    try:
        with db:
            yield db
    finally:
        db.close()


def eligible(license, restrictions):
    text=(license+' '+restrictions).casefold()
    return not re.search(r'\b(?:cc[ -]?by[ -]?(?:nc|nd)|non.?commercial|no derivatives|não comercial|sem derivações|unknown|desconhecida)\b',text)


def register(root, path, *, title, author, source_url, evidence_url, license, attribution='', restrictions='', tags='', approved=False):
    path=Path(path).resolve()
    root=Path(root).resolve()
    try:
        relative=path.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError('Ativo deve estar na pasta de produção local.') from exc
    if approved and (not all(str(x).strip() for x in (title,author,source_url,evidence_url,license))
                     or not eligible(license,restrictions)):
        raise ValueError('Aprovação exige autoria, licença e evidência verificadas.')
    info=fingerprint(path)
    stream=json.loads(command('ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',path))['streams'][0]
    identifier='asset-'+info['sha256'][:20]
    data=(identifier,relative,info['sha256'],f'{info["dhash"]:016x}',title,author,source_url,evidence_url,license,attribution,restrictions,int(approved),tags,stream['width'],stream['height'],datetime.now(UTC).isoformat())
    with connect(root) as db:
        db.execute('''INSERT INTO assets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
            path=excluded.path,title=excluded.title,author=excluded.author,source_url=excluded.source_url,
            evidence_url=excluded.evidence_url,license=excluded.license,attribution=excluded.attribution,
            restrictions=excluded.restrictions,approved=excluded.approved,tags=excluded.tags,checked_at=excluded.checked_at''',data)
        try:
            db.execute('DELETE FROM asset_search WHERE id=?',(identifier,))
            db.execute('INSERT INTO asset_search VALUES (?,?,?,?)',(identifier,title,author,tags))
        except sqlite3.OperationalError:
            pass
    return identifier


def search(root, theme, limit=5):
    tokens=re.findall(r'\w+',theme.casefold())
    if not tokens:
        return []
    with connect(root) as db:
        rows=db.execute('''SELECT assets.*, count(usage.job) AS uses FROM assets LEFT JOIN usage ON usage.asset_id=assets.id
                          WHERE approved=1 GROUP BY assets.id''').fetchall()
        try:
            fts={r[0] for r in db.execute('SELECT id FROM asset_search WHERE asset_search MATCH ?',(' OR '.join('"'+token+'"' for token in tokens),))}
        except sqlite3.OperationalError:
            fts=set()
    matches=[]
    for row in rows:
        hay=' '.join(row[k] for k in ('title','tags','author')).casefold()
        score=sum(token in hay for token in tokens)+int(row['id'] in fts)
        if score and eligible(row['license'],row['restrictions']) and (Path(root)/row['path']).is_file():
            matches.append((score,row['uses'],dict(row)))
    matches.sort(key=lambda x:(-x[0],x[1],x[2]['id']))
    result=[]
    for _,_,row in matches:
        if any((int(row['dhash'],16)^int(old['dhash'],16)).bit_count()<=6 for old in result):
            continue
        result.append(row)
        if len(result)>=limit:
            break
    return result


def approved_path(root, identifier, job=None):
    with connect(root) as db:
        record=db.execute('SELECT * FROM assets WHERE id=? AND approved=1',(identifier,)).fetchone()
        if record is None or not eligible(record['license'],record['restrictions']):
            raise ValueError(f'Ativo não aprovado: {identifier}')
        path=Path(root)/record['path']
        if not path.is_file():
            raise ValueError(f'Ativo ausente: {identifier}')
        with path.open('rb') as handle:
            sha=hashlib.file_digest(handle,'sha256').hexdigest()
        if sha!=record['sha256']:
            raise ValueError(f'Ativo ausente ou alterado: {identifier}')
        if job:
            db.execute('INSERT OR IGNORE INTO usage VALUES (?,?,?)',(identifier,job,datetime.now(UTC).isoformat()))
        return path


def approved_record(root, identifier):
    approved_path(root,identifier)
    with connect(root) as db:
        return dict(db.execute('SELECT * FROM assets WHERE id=?',(identifier,)).fetchone())
