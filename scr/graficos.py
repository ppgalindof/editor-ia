"""Cartões ASS e sincronização conservadora com palavras do Whisper."""
import re
from editor import timecode

STYLES = ('verso', 'destaque', 'rodape', 'imagem')


def align(rows, phrase, start, end):
    tokens, times = [], []
    for row in rows:
        for a, _, word in row:
            if start <= a < end:
                bits = re.findall(r"\w+", word.casefold())
                tokens.extend(bits)
                times.extend([a]*len(bits))
    query = re.findall(r"\w+", phrase.casefold())
    hits = [times[i] for i in range(len(tokens)-len(query)+1)
            if query and tokens[i:i+len(query)] == query]
    if len(hits) != 1:
        raise ValueError(f"{len(hits)} ocorrências de {phrase!r}. Ajuste a janela ou use um tempo manual.")
    return hits[0]


def ass_time(t):
    return timecode(max(0,t)).replace(',','.')[1:-1]

def event(a,b,style,tag,line,layer=1):
    return f'Dialogue: {layer},{ass_time(a)},{ass_time(b)},{style},,0,0,0,,{{{tag}}}{line}\n'

def max_card_size(style, rows):
    y = {'verso': 445, 'destaque': 480, 'rodape': 855, 'imagem': 330}[style]
    return int((1020-y)/((rows-1)*1.22+.5))

def card(start, end, label, rows, x=135, y=445, size=72, shade=True, style="verso"):
    if style not in STYLES:
        raise ValueError(f"Estilo desconhecido: {style}")
    if style == "destaque":
        y, x = 480, 205
    if style == "rodape":
        y, x, shade = 855, 112, False
    if style == "imagem":
        y, x, shade = 330, 110, False
    if y + (len(rows)-1)*size*1.22 + size/2 > 1020:
        raise ValueError("Texto fora da margem inferior. Reduza a fonte ou divida o cartão.")
    result=''
    if style == "rodape":
        result+=event(start,end,'Titulo',r'\an7\pos(0,650)\bord0\shad0\1c&H17130D&\1a&H24&\fad(300,250)\p1',
                      'm 0 0 l 1920 0 1920 430 0 430',0)
    if shade:
        result+=event(start,end,'Titulo',r'\an7\pos(0,0)\bord0\shad0\1c&H17130D&\1a&H62&\fad(450,350)\p1',
                      'm 0 0 l 1920 0 1920 1080 0 1080',0)
    if label:
        result+=event(start,end,'Ref',rf'\an4\pos({x},{y-125})\fs38\fsp5\fad(260,220)',label)
    result+=event(start,end,'Titulo',rf'\an7\pos({x},{y-70})\bord0\shad0\1c&H79ACD6&\fad(180,250)\fscx1\t(0,650,0.7,\fscx100)\p1',
                  'm 0 0 l 145 0 145 4 0 4')
    for i,(at,line) in enumerate(rows):
        top=y+round(i*size*1.22)
        highlight=r'\i1\c&H99CCF0&' if line.startswith('*') else ''
        if style == "destaque":
            effect = rf'\pos({x},{top})\fscx92\fscy92\t(0,420,0.6,\fscx100\fscy100)'
        elif style == "rodape":
            effect = rf'\move({x-65},{top},{x},{top},0,410)'
        else:
            effect = rf'\move({x},{top+24},{x},{top},0,490)'
        anchor = r'\an7' if style == 'imagem' else r'\an4'
        result+=event(at,end,'Titulo',anchor+rf'\fs{size}\fad(220,220)'+effect+highlight,line.lstrip('*'))
    return result
