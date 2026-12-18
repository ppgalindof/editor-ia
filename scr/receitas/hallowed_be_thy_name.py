from pathlib import Path
import json
import math
import subprocess
import sys
import wave
import numpy as np

folder = Path('midia/hallowed-be-thy-name')
export = Path('exports')
ffmpeg = Path.home() / 'AppData/Local/Programs/Stremio/ffmpeg.exe'
source = folder / 'source.mp4'
if (export/'Hallowed-Be-Thy-Name.mp4').exists():
    sys.exit('Existing export preserved. Use scr/editor.ps1 with a new version name.')

cuts = [
    (376.43,413.7,'Before we ask'),
    (30.40,43.76,'The first petition'),
    (511.90,574.47,'God before our needs'),
    (767.80,830.90,'Our Father'),
    (932.42,1013.58,'Nearness and reverence'),
    (1338.05,1452.08,'What hallowed means'),
    (1503.03,1526.90,'Set apart as sacred'),
    (1961.02,2014.72,'A prayer for His glory'),
    (2244.78,2308.97,'The petition becomes a life'),
    (2487.18,2497.63,'The fruit of holiness'),
    (2880.40,2948.60,'Sunday and Monday')]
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

# All times below are source timestamps. Scripture cards use the KJV wording spoken by Hethorn.
titles = [
 [(378.9,385.7,'DAVID R HETHORN',[(379.4,'Before we ask'),(382.2,'*for anything')],100),
  (386,402.1,'MATTHEW  6:9',[(390.45,'Hallowed be'),(392.96,'*thy name.')],112)],
 [(30.65,36.72,'MATTHEW  6:9',[(30.75,'After this manner'),(34.28,'therefore pray ye:')],88),
  (36.75,43.70,'MATTHEW  6:9',[(37.01,'Our Father which art in heaven,'),(41.15,'*hallowed be thy name.')],70)],
 [(535.4,554.6,'THE FIRST DESIRE',[(538.2,'What is our first desire?'),(546.1,'*That God be honoured.')],81),
  (560.6,573.9,'',[(560.72,'The redeemed heart'),(563.62,'*longs to honour God.')],88)],
 [(781.4,801.2,'',[(781.6,'The right to say'),(786.0,'*Father')],104),
  (802.98,820.52,'JOHN  1:12  ·  AS SPOKEN',[(803.22,'As many as received him,'),(809.95,'to them gave he the power'),(815.14,'to become the sons of God,'),(818.30,'*even to them that believe on his name.')],61)],
 [(932.56,949.63,'',[(932.6,'Nearness'),(935.1,'*and reverence')],105),
  (950.85,969.0-0.05,'',[(952.4,'Our Father in heaven'),(962.3,'Near enough to be called Father.'),(965.64,'*High enough to be feared.')],59),
  (993.10,1004.90,'',[(993.28,'He is both near'),(996.38,'*and in heaven.')],89)],
 [(1338.28,1348.42,'MATTHEW  6:9',[(1338.8,'Hallowed'),(1342.97,'*be thy name')],116),
  (1359.87,1378.6,'',[(1360.36,'God is holy'),(1365.58,'*infinitely and eternally.')],83),
  (1379.98,1389.62,'',[(1380.12,'Holy,'),(1380.54,'holy,'),(1380.92,'*holy.')],123),
  (1391.30,1401.0,'EXODUS  15:11  ·  AS SPOKEN',[(1391.47,'Who is like unto the LORD among the gods?'),(1394.05,'Who is like thee, glorious in holiness,'),(1397.78,'*fearful in praises, doing wonders?')],56),
  (1409.34,1418.95,'ISAIAH  6:3',[(1409.46,'Holy, holy, holy is the LORD of hosts:'),(1415.01,'*the whole earth is full of his glory.')],63),
  (1429.78,1439.28,'REVELATION  4:8',[(1430.83,'Holy, holy, holy,'),(1433.69,'Lord God Almighty,'),(1435.60,'*which was, and is, and is to come.')],66),
  (1439.52,1451.94,'HALLOWED',[(1441.36,'Set apart'),(1444.31,'Sanctified'),(1446.95,'*Treated as sacred')],83)],
 [(1511.37,1526.68,'',[(1511.65,'His holiness acknowledged'),(1515.64,'Set apart as sacred'),(1517.73,'*In our hearts and in the world.')],66)],
 [(1967.52,1985.12,'',[(1973.5,'A plea'),(1980.5,'*that God would cause his name to be hallowed.')],58),
  (2009.96,2014.6,'JOHN  12:28',[(2010.72,'Father,'),(2011.92,'*glorify thy name.')],100)],
 [(2245.0,2260.17,'',[(2245.25,'The petition'),(2246.7,'*has to become a life.')],91),
  (2280.54,2286.83,'MATTHEW  5:16  ·  AS SPOKEN',[(2280.65,'Let your light so shine among men,'),(2282.12,'that they may see your good works'),(2284.45,'*and glorify your Father in heaven.')],58),
  (2296.8,2308.75,'',[(2296.9,'Prayer and conduct'),(2304.0,'*belong together.')],80)],
 [(2487.5,2497.46,'',[(2487.6,'Holiness'),(2492.4,'*the fruit of our standing before God')],64)],
 [(2885.53,2891.25,'',[(2885.6,'Does our life'),(2887.0,'*hallow his name?')],90),
  (2931.28,2939.84,'',[(2931.6,'Sunday'),(2935.5,'*Monday')],110)]]
# Plates are intentionally varied. The public-domain painting retains its original aspect ratio.
plates = [
 (0,379.0,402.0,'prayer'),
 (1,30.5,43.65,'bloch'),
 (2,538.0,554.6,'scripture'),
 (3,781.25,802.50,'father'),
 (3,803.0,820.7,'scripture'),
 (4,932.5,949.7,'father'),
 (4,951.2,969.2,'glory'),
 (5,1374.2,1389.7,'sanctuary'),
 (5,1390.9,1401.1,'glory'),
 (5,1409.2,1419.0,'sanctuary'),
 (5,1429.0,1439.35,'glory'),
 (6,1511.2,1526.77,'sanctuary'),
 (7,2009.9,2014.62,'prayer'),
 (8,2245.0,2260.3,'everyday'),
 (8,2280.3,2286.85,'bloch'),
 (10,2885.3,2891.4,'everyday')]

def run(*args):
    subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-y',*map(str,args)],check=True)

if not (folder/'bloch.png').exists():
    run('-i',folder/'bloch-sermon.jpg','-vf','scale=-2:1080,pad=1920:1080:ow-iw-80:0:color=0x181512','-frames:v',1,folder/'bloch.png')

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
    crop='crop=624:350:8:0,scale=1280:720:flags=lanczos,' if i%2==0 else 'scale=1280:720:flags=lanczos,'
    nodes=[f"[0:v]trim=end_frame={count},setpts=N/(30*TB),{crop}format=yuv420p[base]"]
    picture='base'
    for j,(_,a,b,name) in enumerate((p for p in plates if p[0]==i),1):
        offset=round((a-first)*30)
        length=min(round((b-a)*30),count-offset)
        inputs+=['-i',folder/f'{name}.png']
        direction='1-' if (i+j)%2==0 else ''
        motion_filter=f"scale=3840:2160,zoompan=z='1.018+0.065*({direction}on/{length})':x='(iw-iw/zoom)*0.65':y='(ih-ih/zoom)*0.49':d={length}:s=1280x720:fps=30"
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
with wave.open(str(folder/'score.wav'),'wb') as music:
    music.setparams((2,2,rate,0,'NONE','NONE'))
    music.writeframes((bed*32767).astype('<i2').tobytes())

filters='[0:a][1:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.6:LRA=9,aresample=48000,aformat=channel_layouts=stereo[a]'
run('-f','concat','-safe',0,'-i',folder/'concat.txt','-i',folder/'score.wav','-filter_complex',filters,
    '-map','0:v','-map','[a]',*working_encoder,'-g',15,'-bf',2,'-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
    '-c:a','aac','-b:a','384k','-movflags','+faststart','-use_editlist',0,export/'Hallowed-Be-Thy-Name.working.mp4')
(export/'Hallowed-Be-Thy-Name.working.mp4').replace(export/'Hallowed-Be-Thy-Name.mp4')


print(f'Duration {elapsed:.2f}s',flush=True)
