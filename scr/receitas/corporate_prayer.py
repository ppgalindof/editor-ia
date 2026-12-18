from pathlib import Path
import json
import math
import shutil
import subprocess
import sys
import textwrap
import wave
import numpy as np

folder = Path('midia/corporate-prayer')
export = Path('exports')
ffmpeg = Path.home() / 'AppData/Local/Programs/Stremio/ffmpeg.exe'
generated = Path.home() / '.codex/generated_images/01a276d3-9b44-7ca0-9e08-3ae371915061'
motion = Path('motion graphics')
source = folder / 'source.mp4'
for name, prefix in [('gathering','496cf717'),('fellowship','461b5d21')]:
    path = folder / f'{name}.png'
    if not path.exists():
        shutil.copyfile(next(generated.glob('exec-'+prefix+'*.png')), path)

cuts = [
    (968.92,982.45,'Why gather in person?'),
    (289.70,336.51,'Devoted to the prayers'),
    (511.16,545.35,'With one accord'),
    (736.96,771.96,'Boldness in Acts'),
    (996.92,1071.43,'Prayer and unity'),
    (1178.56,1225.99,'Prayer in conflict'),
    (1426.66,1473.0,'Our Father'),
    (1534.41,1569.93,'Bring your need to prayer'),
    (1615.58,1652.28,'Find a way to pray together'),
    (1795.49,1830.65,'Commit to the prayers')]
cuts = [(round(a*30)/30,round(b*30)/30,title) for a,b,title in cuts]
segments = [json.loads(line) for line in (folder/'transcript.jsonl').read_text().splitlines()]

def save(path, text):
    path.write_text(text,encoding='utf8')

def timecode(t):
    ticks=round(t*1000)
    return f'{ticks//3600000:02}:{ticks//60000%60:02}:{ticks//1000%60:02},{ticks%1000:03}'

save(folder/'source.en.srt','\n'.join(f"{i}\n{timecode(row[0][0])} --> {timecode(row[-1][1])}\n{''.join(w[2] for w in row).strip()}\n"
                                        for i,row in enumerate(filter(None,segments),1)))
header = Path('edicao/titulos.ass').read_text(encoding='utf8').split('[Events]')[0]+"""[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def ass_time(t):
    return timecode(max(0,t)).replace(',','.')[1:-1]

def event(a,b,style,tag,line,layer=1):
    return f'Dialogue: {layer},{ass_time(a)},{ass_time(b)},{style},,0,0,0,,{{{tag}}}{line}\n'

def card(start,end,label,rows,x=135,y=445,size=72,shade=True):
    result=''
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
        result+=event(at,end,'Titulo',rf'\an4\fs{size}\fad(220,220)\move({x},{top+24},{x},{top},0,490)'+highlight,line.lstrip('*'))
    return result

# Each group is timed against the source. Translated passages follow the audible wording.
titles = [
 [(969.1,975.9,'JEFFREY HOMSTAD',[(969.75,'Why gather'),(972.25,'*to pray?')],94)],
 [(290.3,294.1,'ACTS  2:37–47',[(290.6,'Corporate prayer')],86),
  (294.2,297.96,'ACTS  2:42',[(294.22,'And they devoted themselves'),(295.85,'to the apostles’ teaching'),(297.10,'*and the fellowship,')],68),
  (298.13,302.02,'ACTS  2:42',[(298.28,'to the breaking of the bread'),(299.6,'*and to the prayers.')],74),
  (305.45,310.3,'',[(305.55,'The prayer'),(305.88,'*meetings')],92)],
 [(529.1,534.7,'',[(529.26,'They get to work.'),(532.32,'*They get to prayer.')],88),
  (535.7,539.65,'ACTS  1:14',[(535.8,'All these with one accord'),(537.78,'were devoting themselves')],72),
  (539.68,545.30,'ACTS  1:14',[(539.7,'to prayer, together with the women'),(541.91,'and Mary the mother of Jesus'),(543.92,'*and his brothers.')],62)],
 [(746.62,752.2,'ACTS  4:24',[(746.78,'Sovereign Lord,'),(748.4,'who made the heaven and the earth'),(750.2,'*and the sea and everything in them.')],62),
  (755.48,758.29,'',[(756.65,'*Power')],123),
  (759.37,764.74,'ACTS  4:31  ·  AS SPOKEN',[(759.41,'When they had prayed earnestly,'),(760.86,'the place where they had gathered'),(762.48,'*together was shaken,')],62),
  (764.9,771.85,'ACTS  4:31  ·  AS SPOKEN',[(765.03,'and they were all filled with the Holy Spirit'),(768.37,'and began to speak the word of God'),(770.3,'*with confidence.')],56)],
 [(997.1,1003.24,'CORPORATE PRAYER',[(997.63,'Prayer and'),(1001.61,'*unity')],96),
  (1011.75,1024.0,'ACTS  2:46  ·  AS EXPLAINED',[(1012.1,'All with one accord'),(1020.05,'*Of one mind')],86),
  (1060.7,1071.36,'',[(1061.4,'They prayed with one mind.'),(1067.12,'*Prayer made them one.')],78)],
 [(1178.70,1187.38,'PRAYER IN CONFLICT',[(1179.25,'Prayer helps knit together'),(1181.29,'*two souls')],77),
  (1202.1,1207.36,'PHILIPPIANS  4:5',[(1202.24,'Let your reasonableness'),(1203.52,'be known to everyone.'),(1205.38,'*The Lord is at hand.')],69),
  (1207.54,1214.53,'PHILIPPIANS  4:6',[(1207.64,'Do not be anxious about anything,'),(1210.52,'but in everything by prayer'),(1212.28,'*and supplication with thanksgiving,')],63),
  (1214.8,1217.41,'PHILIPPIANS  4:6  ·  AS SPOKEN',[(1214.92,'let your request'),(1215.53,'*be made known to God.')],75),
  (1217.43,1225.85,'PHILIPPIANS  4:7',[(1217.48,'And the peace of God,'),(1219.34,'which surpasses all understanding,'),(1221.97,'will guard your hearts and your minds'),(1224.72,'*in Christ Jesus.')],59)],
 [(1430.87,1439.24,'MATTHEW  6:9  ·  AS SPOKEN',[(1431.0,'Our Father,'),(1435.02,'who art in heaven.'),(1437.1,'*Hallowed be thy name.')],82)],
 [(1543.6,1548.65,'',[(1543.7,'Where are you'),(1545.63,'*in your dedication to prayer?')],70),
  (1567.10,1569.88,'JAMES  5:16',[(1567.16,'The prayer of a righteous man'),(1568.30,'*has great power as it is working.')],62)],
 [(1643.60,1652.22,'',[(1643.78,'Find a way'),(1644.48,'*to pray together.')],86)],
 [(1820.7,1830.58,'',[(1822.65,'One faith'),(1824.36,'One baptism'),(1825.55,'*One Spirit')],84)]]
plates = [
 (0,969.15,976.1,'gathering'),
 (1,290.4,306.85,'fellowship'),
 (2,528.7,545.1,'gathering'),
 (3,746.0,752.8,'rays'),(3,758.8,771.8,'gathering'),
 (4,1009.5,1025.0,'fellowship'),(4,1060.8,1071.41,'gathering'),
 (5,1178.7,1187.0,'fellowship'),(5,1201.2,1225.95,'gathering'),
 (6,1430.5,1444.4,'gathering'),
 (7,1564.9,1569.9,'fellowship'),
 (8,1643.3,1652.15,'fellowship'),
 (9,1820.7,1830.64,'gathering')]
rays = motion / 'sun-rays-pass-through-the-clouds-in-the-mountains-4113.mp4'

def run(*args):
    subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-y',*map(str,args)],check=True)

working_encoder=['-c:v','h264_nvenc','-preset','hq','-rc','constqp','-qp','15','-profile:v','high','-pix_fmt','yuv420p']
join_lines=[]
edit=[]
elapsed=0
for i,(first,last,title) in enumerate(cuts):
    key=f'{i+1:02d}'
    seconds=last-first
    count=round(seconds*30)
    ass = folder / f'{key}.ass'
    cards=header
    for start,end,label,rows,size in titles[i]:
        cards+=card(start-first,min(last,end)-first,label,[(at-first,text) for at,text in rows],size=size)
    save(ass,cards)

    inputs=['-ss',f'{first:.6f}','-i',source]
    crop='crop=1216:684,scale=1280:720:flags=lanczos,' if i%2==0 else ''
    nodes=[f"[0:v]trim=end_frame={count},setpts=N/(30*TB),{crop}format=yuv420p[base]"]
    picture='base'
    for j,(_,a,b,name) in enumerate((p for p in plates if p[0]==i),1):
        offset=round((a-first)*30)
        length=min(round((b-a)*30),count-offset)
        if name=='rays':
            inputs+=['-i',rays]
            motion_filter=f'fps=30,scale=1280:720,trim=end_frame={length}'
        else:
            inputs+=['-i',folder/f'{name}.png']
            direction='1-' if (i+j)%2==0 else ''
            motion_filter=f"scale=3840:2160,zoompan=z='1.018+0.07*({direction}on/{length})':x='(iw-iw/zoom)*0.66':y='(ih-ih/zoom)*0.49':d={length}:s=1280x720:fps=30"
        nodes.append(f'[{j}:v]{motion_filter},format=yuva420p,fade=in:0:18:alpha=1,fade=out:{length-21}:20:alpha=1,setpts=(N+{offset})/(30*TB)[plate{j}]')
        nodes.append(f'[{picture}][plate{j}]overlay=eof_action=pass[p{j}]')
        picture=f'p{j}'
    fade=f',fade=out:st={seconds-1.0}:d=0.96' if i==len(cuts)-1 else ''
    nodes.append(f'[{picture}]ass={ass.as_posix()}{fade}[picture]')
    af=f'[0:a]aresample=48000,highpass=f=72,equalizer=f=260:t=q:w=1:g=-2,acompressor=threshold=0.125:ratio=2:attack=10:release=140:makeup=1.30,afade=t=in:d=0.035,afade=t=out:st={seconds-0.045}:d=0.045,apad,atrim=end_sample={count*1600},asetpts=PTS-STARTPTS[voice]'
    nodes.append(af)
    out=folder/f'chapter-{key}.mov'
    if not out.exists() or key in sys.argv[1:]:
        print('Rendering',title,flush=True)
        temp=out.with_name(out.stem+'.working.mov')
        run(*inputs,'-filter_complex_threads',2,'-filter_complex',';'.join(nodes),'-map','[picture]','-map','[voice]',
            *working_encoder,'-c:a','pcm_s16le','-ac',2,'-t',f'{seconds:.6f}',temp)
        temp.replace(out)
    join_lines.append(f"file '{out.name}'\n")
    edit.append(dict(title=title,source_in=first,source_out=last,timeline_in=elapsed,frames=count,media=str(out)))
    elapsed+=count/30

save(folder/'edit.json',json.dumps({'fps':30,'duration':elapsed,'cuts':edit,'illustrations':plates},indent=2))
save(folder/'concat.txt',''.join(join_lines))
rate=48000
samples=round(elapsed*rate)
bed=np.zeros((samples,2),dtype=np.float32)
for j,start in enumerate(range(0,int(elapsed),13)):
    chord=[(38,57,64),(34,53,62),(41,57,60),(36,55,62)][j%4]
    for index,pitch in enumerate(chord):
        pos=round((start+index*.24)*rate)
        part=bed[pos:pos+rate*20]
        t=np.arange(len(part))/rate
        phase=t*(2*math.pi*440*2**((pitch-69)/12))
        envelope=np.minimum(1,t/4)**2*np.maximum(0,1-t/20)**1.6
        tone=(np.sin(phase)+.21*np.sin(phase*2.001))*envelope*(.020 if index==0 else .010)
        part[:,0]+=tone*(1+(-1)**index*.2)
        part[:,1]+=tone*(1-(-1)**index*.2)
bed*=np.clip((elapsed-np.arange(samples)/rate)/3,0,1)[:,None]
with wave.open(str(folder/'score.wav'),'wb') as music:
    music.setparams((2,2,rate,0,'NONE','NONE'))
    music.writeframes((bed*32767).astype('<i2').tobytes())

filters='[0:a][1:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.6:LRA=9,aresample=48000,aformat=channel_layouts=stereo[a]'
run('-f','concat','-safe',0,'-i',folder/'concat.txt','-i',folder/'score.wav','-filter_complex',filters,
    '-map','0:v','-map','[a]',*working_encoder,'-g',15,'-bf',2,'-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
    '-c:a','aac','-b:a','384k','-movflags','+faststart','-use_editlist',0,export/'Why-the-Church-Prays-Together.working.mp4')
(export/'Why-the-Church-Prays-Together.working.mp4').replace(export/'Why-the-Church-Prays-Together.mp4')

cover=header+event(0,1,'Ref',r'\an4\pos(117,217)\fs47\fsp8','ACTS  2:42')
cover+=event(0,1,'Titulo',r'\an4\pos(105,420)\fs157','Why pray')
cover+=event(0,1,'Titulo',r'\an4\pos(98,610)\fs176\i1\c&H93C9EF&','together?')
save(folder/'thumb.ass',cover)
run('-i',folder/'gathering.png','-vf',f'scale=1920:1080,ass={folder.as_posix()}/thumb.ass',
    '-frames:v',1,'-q:v',2,export/'Why-the-Church-Prays-Together-thumbnail.jpg')
print(f'Duration {elapsed:.2f}s',flush=True)
