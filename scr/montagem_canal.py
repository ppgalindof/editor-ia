"""Montagem Tomoteros. Os tempos do plano são segundos da fonte."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import math
import re
import wave
import xml.etree.ElementTree as ET

from editor import command, probe, transcript, validate
from graficos import STYLES, align, card
from fonte import save_json
from movimento import render as render_motion


def parse(folder, duration, fps=30):
    cuts, titles, plates = [], [], []
    words = None
    lines = (folder/'plano.txt').read_text(encoding='utf-8-sig').splitlines()
    for number, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        try:
            op, start, end, data = line.split(maxsplit=3)
            a, b = float(start), float(end)
            if not 0 <= a < b <= duration:
                raise ValueError("tempo fora da fonte")
            if op == '>':
                if round(b*fps) - round(a*fps) < 2:
                    raise ValueError("corte curto demais")
                cuts.append((float(round(a*fps)/fps), float(round(b*fps)/fps), data))
                titles.append([])
                continue
            # A source-time event can reach the unrounded cut boundary.
            tolerance = 0.5 / fps + 0.001
            if not cuts or a < cuts[-1][0]-tolerance or b > cuts[-1][1]+tolerance:
                raise ValueError("evento fora do corte")
            if op == '@':
                if not re.fullmatch(r'[\w-]+\.(png|jpe?g)', data, re.I) or not (folder/data).is_file():
                    raise ValueError(f"imagem ausente ou nome inválido: {data}")
                if b-a < 1.4:
                    raise ValueError("imagem curta demais para as transições")
                plates.append((len(cuts)-1, a, b, data))
            elif op.startswith('+'):
                style = op[1:] or 'verso'
                if style not in STYLES:
                    raise ValueError("estilo desconhecido")
                head, *parts = [item.strip() for item in data.split('|')]
                size, *label = head.split(maxsplit=1)
                rows = []
                for item in parts:
                    at, text = item.split(maxsplit=1)
                    if at == 'auto':
                        if words is None:
                            words = transcript(folder)
                        at = align(words, text, a, b)
                        print(f'{number}: {at:g}s {text[:36]}')
                    if not (rows[-1][0] if rows else a) <= float(at) < b:
                        raise ValueError("tempo de linha fora de ordem ou do cartão")
                    rows.append((float(at), text))
                if not rows or not 1 <= int(size) <= 200:
                    raise ValueError("cartão sem linhas ou tamanho inválido")
                entry = (a, b, ''.join(label), rows, int(size), style)
                card(*entry[:4], size=entry[4], style=style)
                titles[-1].append(entry)
            else:
                raise ValueError("use >, @ ou +")
        except ValueError as exc:
            raise ValueError(f"plano.txt linha {number}: {exc}") from exc
    if not cuts:
        raise ValueError("plano vazio")
    for index, entries in enumerate(titles):
        for a, b, _, _, _, style in entries:
            if style == 'imagem' and sum(i == index and start <= a and b <= end
                                         for i, start, end, _ in plates) != 1:
                raise ValueError(f"Cartão +imagem em {a:g}s deve estar dentro de uma única imagem @ do corte.")
    return cuts, titles, plates


def run(*args):
    command('ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', *args)


def score(path, elapsed):
    import numpy as np
    rate=48000
    samples=round(elapsed*rate)
    bed=np.zeros((samples,2),dtype=np.float32)
    for j,start in enumerate(range(0,int(elapsed),13)):
        chord=[(40,59,67),(36,55,64),(43,59,62),(38,57,66)][j%4]
        for index,pitch in enumerate(chord):
            pos=round((start+index*.24)*rate)
            part=bed[pos:pos+rate*20]
            t=np.arange(len(part))/rate
            phase=t*(2*math.pi*440*2**((pitch-69)/12))
            envelope=np.minimum(1,t/4)**2*np.maximum(0,1-t/20)**1.6
            tone=(np.sin(phase)+.21*np.sin(phase*2.001))*envelope*(.015 if index==0 else .009)
            part[:,0]+=tone*(1+(-1)**index*.2)
            part[:,1]+=tone*(1-(-1)**index*.2)
    bed*=np.clip((elapsed-np.arange(samples)/rate)/3,0,1)[:,None]
    with wave.open(str(path),'wb') as music:
        music.setparams((2,2,rate,0,'NONE','NONE'))
        music.writeframes((bed*32767).astype('<i2').tobytes())


def timeline(folder, data, name):
    cuts=data['cuts']
    fps=Fraction(data['fps'])
    duration=sum(row['frames'] for row in cuts)
    doc=ET.Element('xmeml',version='5')

    def add(parent,tag,value=None,**attrs):
        node=ET.SubElement(parent,tag,attrs)
        if value is not None:
            node.text=str(value)
        return node

    def rate(parent):
        clocks=add(parent,'rate')
        add(clocks,'timebase',round(fps))
        add(clocks,'ntsc','TRUE' if fps.denominator==1001 else 'FALSE')

    def audio_format(parent):
        add(parent,'depth',16)
        add(parent,'samplerate',48000)
        add(parent,'channelcount',2)

    def video_format(parent):
        rate(parent)
        add(parent,'width',data.get('width',1280))
        add(parent,'height',data.get('height',720))
        add(parent,'anamorphic','FALSE')
        add(parent,'pixelaspectratio','square')
        add(parent,'fielddominance','none')

    sequence=add(doc,'sequence',id='sequence-1')
    add(sequence,'name',name.replace('-', ' '))
    add(sequence,'duration',duration)
    rate(sequence)
    timecode=add(sequence,'timecode')
    rate(timecode)
    add(timecode,'string','00:00:00:00')
    add(timecode,'frame',0)
    add(timecode,'displayformat','NDF')
    media=add(sequence,'media')
    video=add(media,'video')
    video_format(add(add(video,'format'),'samplecharacteristics'))
    picture_track=add(video,'track')
    audio=add(media,'audio')
    add(audio,'numOutputChannels',2)
    audio_format(add(add(audio,'format'),'samplecharacteristics'))
    voice_tracks=[add(audio,'track') for _ in range(2)]
    score_tracks=[add(audio,'track') for _ in range(2)]

    def clip(track, clip_id, file_name, file_id, kind, start, length, name, define_file=False, source_channel=1):
        item=add(track,'clipitem',id=clip_id)
        add(item,'name',name)
        add(item,'enabled','TRUE')
        add(item,'duration',length)
        rate(item)
        for tag,value in [('start',start),('end',start+length),('in',0),('out',length)]:
            add(item,tag,value)
        file=add(item,'file',id=file_id)
        if define_file:
            path=(folder/file_name).resolve()
            add(file,'name',path.name)
            add(file,'pathurl',path.as_uri())
            rate(file)
            add(file,'duration',length)
            file_media=add(file,'media')
            if kind=='video':
                video_format(add(add(file_media,'video'),'samplecharacteristics'))
            file_audio=add(file_media,'audio')
            audio_format(add(file_audio,'samplecharacteristics'))
            add(file_audio,'channelcount',2)
        source_track=add(item,'sourcetrack')
        add(source_track,'mediatype',kind)
        add(source_track,'trackindex',source_channel)

    for i,row in enumerate(cuts,1):
        start=round(row['timeline_in']*fps)
        args=(start,row['frames'],row['title'])
        asset=Path(row['media']).resolve().relative_to(folder.resolve())
        clip(picture_track,f'v-{i}',asset,f'chapter-{i}','video',*args,define_file=True)
        for channel,track in enumerate(voice_tracks,1):
            clip(track,f'a-{channel}-{i}',asset,f'chapter-{i}','audio',*args,source_channel=channel)
    for channel,track in enumerate(score_tracks,1):
        clip(track,f'score-{channel}',data['score'],'score','audio',0,duration,'Original score',define_file=channel==1,source_channel=channel)

    ET.indent(doc)
    xml=ET.tostring(doc,encoding='unicode')
    (folder/f'{name}.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+xml, encoding='utf8')

def export_video(media, name, music, tmp, data, encoder, copy_ok):
    filters = ('[0:a][1:a]amix=inputs=2:duration=first:normalize=0,'
               'loudnorm=I=-16:TP=-1.6:LRA=9,aresample=48000,aformat=channel_layouts=stereo[a]')
    for copy in ([True, False] if copy_ok else [False]):
        try:
            run('-f','concat','-safe',0,'-i',media/f'{name}.txt','-i',music,'-filter_complex',filters,
                '-map','0:v','-map','[a]',*(['-c:v','copy'] if copy else encoder),
                '-c:a','aac','-b:a','384k','-movflags','+faststart','-use_editlist',0,tmp)
            validate(tmp, data)
            return 'copy' if copy else 'encode'
        except ValueError as exc:
            if not copy:
                raise
            print("Cópia incompatível. Recodificando uma vez.", str(exc)[-180:])


def build(folder, name=None, reencode=False):
    source = folder/'source.mp4'
    video, audio, duration = probe(source)
    fps = Fraction(video.get('avg_frame_rate','0/1'))
    if fps not in (Fraction(30), Fraction(30000,1001)) or Fraction(video.get('r_frame_rate','0/1')) != fps or not audio:
        raise ValueError("Modelo para fonte com áudio a 30 ou 29,97 fps constantes. Adapte a receita à taxa original.")
    rate = f'{fps.numerator}/{fps.denominator}'
    if video['width']*9 != video['height']*16 or video.get('color_transfer') in ('smpte2084','arib-std-b67'):
        raise ValueError("Adapte o modelo a esta proporção ou faixa dinâmica.")
    width, height = (1920,1080) if video['height'] >= 1080 else (1280,720)
    cuts, titles, plates = parse(folder, duration, fps)
    total = sum(round((b-a)*fps) for a,b,_ in cuts)
    print(f"{len(cuts)} cortes, {sum(map(len,titles))} cartões, {len(plates)} imagens, {total} quadros ({float(total/fps):.2f}s)")
    if not name:
        return
    if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
        raise ValueError("Nome de exportação inválido.")
    export = Path('exports')
    export.mkdir(exist_ok=True)
    target = export/f'{name}.mp4'
    if target.exists():
        raise ValueError("MP4 já existe. Use um nome novo, por exemplo com -v2.")
    media = folder/'render'
    media.mkdir(exist_ok=True)
    save = lambda path, text: path.write_text(text, encoding='utf8')

    template = Path('edicao/titulos.ass')
    if not template.is_file():
        template = Path(__file__).resolve().parents[1]/'config/templates/titulos.ass'
    header = template.read_text(encoding='utf8').split('[Events]')[0] + (
        '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n')
    # Cada revisão conserva os capítulos anteriores. Reutilizar apenas entradas idênticas.
    version = hashlib.sha256(b''.join(Path(__file__).with_name(name).read_bytes()
                                     for name in ('montagem_canal.py', 'graficos.py', 'movimento.py'))).hexdigest()[:12]
    stamp = (version, source.stat().st_size, source.stat().st_mtime_ns)
    def digest(*parts):
        return hashlib.sha256(repr(parts).encode()).hexdigest()[:16]
    reused = 0
    progress = folder/'progresso.local.json'
    state = dict(name=name, status='capítulos', total=len(cuts), completed=0, reencode=reencode)
    save_json(progress, state)
    working_encoder=['-c:v','h264_nvenc','-preset','hq','-rc','constqp','-qp','15','-profile:v','high','-pix_fmt','yuv420p',
                     '-g',15,'-bf',2,'-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-r',rate]
    join_lines=[]
    edit=[]
    elapsed=0
    for i,(first,last,title) in enumerate(cuts):
        key=f'{i+1:02d}'
        seconds=last-first
        count=round(seconds*fps)
        cards=header
        for start,end,label,rows,size,style in titles[i]:
            if style != 'imagem':
                cards+=card(start-first,min(last,end)-first,label,[(at-first,text) for at,text in rows],size=size,style=style)
        images = [(a,b,f,(folder/f).stat().st_size,(folder/f).stat().st_mtime_ns)
                  for idx,a,b,f in plates if idx == i]
        uid = digest(stamp, first, last, i%2, i==len(cuts)-1, images, cards, titles[i])
        ass = media / f'{uid}.ass'
        save(ass,cards)
        out=media/f'chapter-{uid}.mov'
        cached = False
        if out.exists():
            try:
                v, a, _ = probe(out)
                cached = int(v.get('nb_frames',0)) == count and a.get('codec_name') == 'pcm_s16le'
            except ValueError:
                pass

        inputs=['-ss',f'{first:.6f}','-i',source]
        scale=f'scale={width}:{height}:flags=lanczos,'
        crop='crop=trunc(iw*0.975/2)*2:trunc(ih*0.975/2)*2,'+scale if i%2==0 else scale
        nodes=[f"[0:v]trim=end_frame={count},setpts=N/(({rate})*TB),{crop}format=yuv420p[base]"]
        picture='base'
        for j,(_,a,b,image) in enumerate((p for p in plates if p[0]==i),1):
            offset=round((a-first)*fps)
            length=min(round((b-a)*fps),count-offset)
            illustrated = [entry for entry in titles[i] if entry[-1] == 'imagem' and a <= entry[0] and entry[1] <= b]
            motion = media/f'motion-{uid}-{j}.mp4'
            if not cached:
                render_motion(folder/image, motion, width, height, rate, length,
                              reverse=(i+j)%2==0, illustrated=bool(illustrated))
            inputs+=['-i',motion]
            graphics = ''
            if illustrated:
                plate_ass = media/f'{uid}-image-{j}.ass'
                origin = first + float(offset/fps)
                text = header
                for start,end,label,rows,size,style in illustrated:
                    text += card(start-origin, end-origin, label, [(at-origin,line) for at,line in rows],
                                 size=size, style=style)
                save(plate_ass, text)
                graphics = f'ass={plate_ass.as_posix()},'
            nodes.append(f'[{j}:v]{graphics}format=yuva420p,fade=in:0:14:alpha=1,fade=out:{length-15}:14:alpha=1,setpts=(N+{offset})/(({rate})*TB)[plate{j}]')
            nodes.append(f'[{picture}][plate{j}]overlay=eof_action=pass[p{j}]')
            picture=f'p{j}'
        fade=f',fade=out:st={seconds-1.0}:d=0.96' if i==len(cuts)-1 else ''
        nodes.append(f'[{picture}]ass={ass.as_posix()}{fade}[picture]')
        af=f'[0:a]aresample=48000,highpass=f=72,equalizer=f=260:t=q:w=1:g=-2,acompressor=threshold=0.125:ratio=2:attack=10:release=140:makeup=1.30,afade=t=in:d=0.035,afade=t=out:st={seconds-0.045}:d=0.045,apad,atrim=end_sample={round(count*48000/fps)},asetpts=PTS-STARTPTS[voice]'
        nodes.append(af)
        if cached:
            reused += 1
        else:
            temp=out.with_name(out.stem+'.working.mov')
            run(*inputs,'-filter_complex_threads',2,'-filter_complex',';'.join(nodes),'-map','[picture]','-map','[voice]',
                *working_encoder,'-c:a','pcm_s16le','-ac',2,'-t',f'{seconds:.6f}',temp)
            rendered, _, _ = probe(temp)
            if int(rendered.get('nb_frames',0)) != count:
                raise ValueError(f"Verifique a duração do capítulo {key}")
            temp.replace(out)
        join_lines.append(f"file '{out.name}'\n")
        edit.append(dict(title=title,source_in=first,source_out=last,timeline_in=elapsed,frames=count,media=str(out)))
        elapsed+=float(count/fps)
        state['completed'] = i+1
        save_json(progress, state)


    print(f"{reused} capítulos reaproveitados de {len(cuts)}.")
    state['status'] = 'trilha'
    save_json(progress, state)
    music = media/f'score-{version}-{total}.wav'
    if not music.exists():
        tmp = music.with_suffix('.working.wav')
        score(tmp, elapsed)
        tmp.replace(music)
    data = dict(fps=30 if fps==30 else rate, width=width, height=height, duration=elapsed, cuts=edit, illustrations=plates, score=music.name)
    save(media/f'{name}.json',json.dumps(data,indent=2))
    save(media/f'{name}.txt',''.join(join_lines))
    save(media/f'{name}.plano.txt',(folder/'plano.txt').read_text(encoding='utf-8-sig'))
    timeline(media, data, name)
    tmp = export/f'{name}.working.mp4'
    state['status'] = 'exportação'
    save_json(progress, state)
    mode = export_video(media, name, music, tmp, data, working_encoder, not reencode)
    tmp.rename(target)
    state.update(status='validado', mode=mode, size=target.stat().st_size, mtime=target.stat().st_mtime_ns)
    save_json(progress, state)
    print(target, media/f'{name}.xml', mode)
