"""Atomic JSON writes that tolerate temporary Windows sharing violations."""
import json
from pathlib import Path
import time


def replace_file(source, target):
    # Windows readers and antivirus can briefly deny replacing an open file.
    for attempt in range(12):
        try:
            source.replace(target)
            return
        except OSError as exc:
            if getattr(exc,'winerror',None) not in (5,32,33) or attempt==11:
                raise
            time.sleep(min(.05*2**attempt,.5))


def save_json(path, data):
    path=Path(path)
    temporary=path.with_suffix('.working.json')
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    replace_file(temporary,path)
