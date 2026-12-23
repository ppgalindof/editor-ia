"""Contract compilation from block IDs and spoken anchors to the legacy plan."""
from difflib import SequenceMatcher
import re
import unicodedata


def normalize(text):
    return re.findall(r'\w+', unicodedata.normalize('NFKC', text).casefold())


def words(rows):
    return [(float(a), float(b), token) for row in rows for a,b,text in row
            for token in normalize(text)]


def compact(rows):
    blocks = {}
    for row in rows:
        for a, _, text in row:
            key = int(a // 60)
            blocks.setdefault(key, []).append(text)
    return [{'id': f'b{key:03d}', 'text': ''.join(parts).strip()} for key,parts in blocks.items()]


def locate(tokens, phrase, start, end, fuzzy=True, start_before=None):
    query = normalize(phrase)
    if not query:
        raise ValueError('Âncora vazia.')
    window = [w for w in tokens if start <= w[0] < end]
    values = [w[2] for w in window]
    # A card's text can use words after its end as disambiguating context.
    # The matched first word must still occur within the display interval.
    start_before=end if start_before is None else min(end,start_before)
    matches = [(i, i+len(query), 1.0) for i in range(len(values)-len(query)+1)
               if window[i][0]<start_before and values[i:i+len(query)] == query]
    if not matches and fuzzy and len(query) >= 5:
        for size in range(max(1,len(query)-1),len(query)+2):
            for i in range(len(values)-size+1):
                if window[i][0]>=start_before:
                    continue
                ratio = SequenceMatcher(None, query, values[i:i+size], autojunk=False).ratio()
                if ratio >= .90:
                    matches.append((i,i+size,ratio))
        matches.sort(key=lambda item:-item[2])
        # A nearby window around the same occurrence is not a second occurrence.
        if matches:
            first = matches[0]
            competing = [m for m in matches[1:] if abs(m[0]-first[0]) > 1 and m[2] >= first[2]-.05]
            matches = [first,*competing]
    if len(matches) != 1:
        raise ValueError(f'Âncora {phrase!r}: {len(matches)} correspondências confiáveis na janela.')
    a,b,confidence = matches[0]
    return window[a][0], window[b-1][1], confidence


def window(first, last):
    if not all(re.fullmatch(r'b\d{3,}', value) for value in (first,last)):
        raise ValueError('ID de bloco inválido.')
    a,b = int(first[1:])*60, (int(last[1:])+1)*60
    if a >= b:
        raise ValueError('Janela de blocos invertida.')
    return a,b


def resolve_selection(rows, selection, duration):
    tokens = words(rows)
    result = []
    seen = set()
    for entry in selection['segments']:
        identifier = entry['id']
        if identifier in seen:
            raise ValueError('ID de trecho repetido.')
        seen.add(identifier)
        a,b = window(entry['first_block'], entry['last_block'])
        start,_,c1 = locate(tokens,entry['start_anchor'],a,b)
        _,end,c2 = locate(tokens,entry['end_anchor'],start,b)
        if end <= start:
            raise ValueError('Fim da fala anterior ao início.')
        # Add handles only in silence, so the adjacent unselected words
        # do not leak into the beginning or end of a cut.
        previous_end = max((w[1] for w in tokens if w[1] <= start), default=0)
        next_start = min((w[0] for w in tokens if w[0] >= end), default=duration)
        start,end = max(0,start-.15,previous_end),min(duration,end+.24,next_start)
        result.append({'id':identifier,'start':start,'end':end,'title':entry['purpose'],
                       'confidence':min(c1,c2),'text':' '.join(w[2] for w in tokens if start<=w[0]<end)})
    return result


def compile_plan(folder, rows, segments, direction, assets, duration, fps):
    from montagem_canal import parse
    from graficos import max_card_size
    import shutil
    tokens = words(rows)
    entries = {s['id']:s for s in segments}
    grouped = {s['id']:[] for s in segments}
    for scene in direction['scenes']:
        if scene['segment_id'] not in entries:
            raise ValueError('Cena vinculada a trecho inexistente.')
        segment = entries[scene['segment_id']]
        start,_,_ = locate(tokens,scene['start_anchor'],segment['start'],segment['end'])
        _,end,_ = locate(tokens,scene['end_anchor'],start,segment['end'])
        a,b = max(segment['start'],start-.35),min(segment['end'],end+.45)
        style = scene['style']
        identifier = scene.get('asset_id','')
        if style == 'imagem' and not identifier:
            raise ValueError('Cena ilustrada sem ativo aprovado.')
        line_times = []
        for line in scene['lines']:
            at,_,_ = locate(tokens,line['anchor'],a,segment['end'],start_before=b)
            label = ('*' if line['highlight'] else '') + line['text']
            if any(c in label for c in '|\n\r{}'):
                raise ValueError('Texto do cartão contém delimitador inválido.')
            line_times.append((at,label))
        label = scene['label']
        if any(c in label for c in '|\r\n{}'):
            raise ValueError('Rótulo inválido.')
        target_name=None
        if identifier:
            source = assets(identifier)
            target = folder / (identifier + source.suffix.lower())
            if not target.exists():
                shutil.copy2(source,target)
            elif target.read_bytes()!=source.read_bytes():
                raise ValueError('Ativo local diferente da versão aprovada.')
            target_name=target.name
        size = min(scene['size'], max_card_size(style, len(line_times)))
        grouped[segment['id']].append(dict(start=a,end=b,style=style,size=size,label=label,
                                           rows=line_times,asset=target_name))
    lines=[]
    for segment in segments:
        title=segment['title'].replace('\r',' ').replace('\n',' ')
        lines.append(f'> {segment["start"]:.3f} {segment["end"]:.3f} {title}')
        scenes=sorted(grouped[segment['id']],key=lambda scene:scene['start'])
        for index,scene in enumerate(scenes):
            a,b=scene['start'],scene['end']
            if index+1<len(scenes):
                b=min(b,scenes[index+1]['start'])
            if b<=a or any(round(at*fps)>=round(b*fps) for at,_ in scene['rows']):
                raise ValueError(f'Tempo insuficiente para exibir as linhas do cartão {scene["label"] or scene["style"]} '
                                 f'em {segment["id"]}. Revise as âncoras antes de montar.')
            if scene['asset']:
                lines.append(f'@ {a:.3f} {b:.3f} {scene["asset"]}')
            labels=' | '.join(f'{at:.3f} {label}' for at,label in scene['rows'])
            lines.append(f'+{scene["style"]} {a:.3f} {b:.3f} {scene["size"]} {scene["label"]} | {labels}')
    target=folder/'plano.txt'
    content='\n'.join(lines)+'\n'
    if target.exists() and target.read_text(encoding='utf-8-sig') != content:
        raise ValueError('Plano existente preservado; use um novo job para uma revisão.')
    created = not target.exists()
    if created:
        working=folder/'plano.working.txt'
        working.write_text(content,encoding='utf8')
        working.replace(target)
    try:
        parse(folder,duration,fps)
    except ValueError:
        if created:
            target.replace(folder/'plano.invalid.local.txt')
        raise
    return target
