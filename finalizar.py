from montagem import *
import math

lines="""270.91 Se Moisés não viu a essência divina,
275.38 a glória divina,
277.82 então o que ele viu?
248.86 O Senhor disse a Moisés:
252.58 “Há um lugar junto a mim.|Fique de pé sobre a rocha.
256.32 Quando a minha glória passar,
258.41 vou colocá-lo numa fenda da rocha
260.71 e cobri-lo com a minha mão|até que eu tenha passado.
264.09 Depois tirarei a mão,|e você me verá pelas costas.
267.50 Mas o meu rosto ninguém verá.”
299.98 Ele não viu a glória em si.
301.47 Viu o que acabara de passar,
304.07 o brilho que ficou.
307.21 Foi por isso que seu rosto brilhou,
310.35 mas só por algum tempo.
312.79 Era uma glória passageira.
316.22 Ela não durou.
216.10 Mas, por meio da encarnação,
219.16 vemos a glória de Deus|no rosto de Jesus Cristo,
223.01 que é a imagem do Deus invisível.
1363.86 Certamente vemos o amor|de Jesus por nós
1366.43 quando ele dá a vida na cruz.
1368.89 Mas também vemos o amor do Pai por nós
1371.63 quando Jesus dá a vida na cruz.
1396.43 Ele revela o amor do Pai
1400.73 em sua morte.
1443.27 Ele torna visível|o que antes era invisível.
1447.15 Ninguém jamais viu a Deus.
1449.41 Até agora.
1451.19 E vemos Deus, vemos a glória de Deus
1454.01 no rosto do Cristo encarnado.
1459.40 É por isso que Jesus pôde dizer:
1461.98 “Quem me viu, viu o Pai.”
1596.52 Se ele revela o Pai|e nós somos o seu corpo,
1600.42 o que isso diz sobre nós?
1603.93 Ao segui-lo, nós também|devemos revelar o Pai.
1609.49 Devemos ser imagens|da imagem do Deus invisível.
1613.43 Isso é salvação.
1615.16 É sermos moldados à imagem de Cristo
1617.59 para participarmos da comunhão,
1619.68 da comunhão entre o Pai e o Filho."""
subs=[]
for row in lines.splitlines():
    t,line=row.split(' ',1)
    t=float(t)
    i=next(i for i,c in enumerate(cuts) if c[0]<=t<c[1])
    start=max(edits[i]['timeline']/fps,at(i,t))
    end=min(start+4.6,(edits[i]['timeline']+edits[i]['fim_exclusivo']-edits[i]['inicio'])/fps-.045)
    if subs:
        subs[-1][1]=min(subs[-1][1],start-.025)
    subs.append([start,end,line.replace('|','\n')])
subs[-1][1]=duration-1.04
save('entrega/legendas.pt-BR.srt',srt(subs))
header="""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Fala,Segoe UI Semibold,63,&H00EEF3F5,&H00FFFFFF,&H30101010,&H70101010,0,0,0,0,100,100,0,0,1,3,2,2,90,90,79,1
Style: Titulo,Georgia,90,&H00EEF3F5,&H00FFFFFF,&H80101010,&HA0101010,0,0,0,0,100,100,0,0,1,0,2,4,0,0,0,1
Style: Ref,Segoe UI Semibold,36,&H006DA4C5,&H00FFFFFF,&H80101010,&HA0101010,0,0,0,0,100,100,5,0,1,0,1,4,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def stamp(t):
    return timecode(t).replace(',','.') [1:-1]
def event(a,b,style,line):
    return f'Dialogue: 0,{stamp(a)},{stamp(b)},{style},,0,0,0,,{line}\n'
def title(a,b,x,y,ref,line,size):
    return event(a,b,'Ref',r'{\fad(450,400)\pos(' +f'{x},{y-84}'+r')}' +ref)+event(a+.28,b,'Titulo',r'{\fad(600,450)\move('+f'{x},{y+22},{x},{y},0,950)'+r'\fs'+str(size)+'}'+line)
motion=title(12.9,22.2,150,457,'ÊXODO   33.21–23','A fenda da rocha',83)
motion+=title(50,58.8,1210,465,'JOÃO   1.18',r'O Deus\N{\i1}invisível',86)
motion+=title(93,98.7,1160,458,'JOÃO   14.9',r'Quem me viu,\N{\i1}viu o Pai.',76)
motion+=title(100.5,105,1170,470,'PREGAÇÃO','Johnathan Brown',65)
save('edicao/titulos.ass',header+motion)
save('edicao/legendas.ass',header+''.join(event(a,b,'Fala',line.replace('\n',r'\N')) for a,b,line in subs))
thumb=event(0,1,'Ref',r'{\pos(125,244)\fs46\fsp9}JOÃO  1.18')+event(0,1,'Titulo',r'{\pos(115,425)\fs160}O que')+event(0,1,'Titulo',r'{\pos(113,602)\fs198\i1\c&H96C9E9&}Moisés')+event(0,1,'Titulo',r'{\pos(115,793)\fs184}viu?')
save('edicao/capa.ass',header+thumb)
run('-i','midia/rocha.png','-vf','scale=1920:1080,ass=edicao/capa.ass','-frames:v',1,'-q:v',2,'entrega/capa.jpg')

rate=48000
music=np.zeros((round(duration*rate),2),dtype=np.float32)
def note(start,length,midi,gain,pan,attack):
    pos=round(start*rate)
    part=music[pos:pos+round(length*rate)]
    t=np.arange(len(part))/rate
    phase=t*2*math.pi*440*2**((midi-69)/12)
    env=np.minimum(t/attack,1)**2*np.maximum(0,1-t/length)**2
    tone=(np.sin(phase)+.34*np.sin(phase*2.002)+.09*np.sin(phase*3.01))*env*gain
    part[:,0]+=tone*(1-pan)
    part[:,1]+=tone*(1+pan)
for i,start in enumerate([0,10,20,31,40,49,59,69,77,87,94,100,109,118]):
    chord=[(38,57,65,69),(34,53,62,69),(41,57,60,67),(36,55,62,64)][i%4]
    if i==13:
        chord=(41,53,60,69)
    for j,pitch in enumerate(chord):
        note(start+j*.24,17,pitch,.029 if j==0 else .016,(-1)**j*.26,2.4)
    note(start+1.6,7,chord[-1]+12,.009,.18,.025)
music*=np.clip((duration-np.arange(len(music))/rate)/3,0,1)[:,None]
with wave.open('midia/comunhao.wav','wb') as track:
    track.setparams((2,2,rate,0,'NONE','NONE'))
    track.writeframes((music*32767).astype('<i2').tobytes())
shots=[('rocha',13,26),('cruz',60,71)]
for name,start,end in shots:
    output=f'midia/{name}.mp4'
    n=round((end-start)*fps)
    if not Path(output).exists():
        run('-i',f'midia/{name}.png','-vf',f"scale=5760:3240,zoompan=z='1+0.09*on/{n}':x='(iw-iw/zoom)*0.72':y='(ih-ih/zoom)*0.47':d={n}:s=1920x1080:fps=24000/1001",*encoder,output)
inputs=[]
filters=[]
streams=''
for i,e in enumerate(edits):
    inputs+=['-i',f'midia/trecho{i+1}.mp4' if i not in (3,4) else f'midia/corte{i+1}.mp4']
    n=e['fim_exclusivo']-e['inicio']
    filters.extend([f'[{i}:v]trim=end_frame={n},setpts=PTS-STARTPTS[v{i}]',f'[{i}:a]apad,atrim=end_sample={n*2002},asetpts=PTS-STARTPTS[a{i}]'])
    streams+=f'[v{i}][a{i}]'
filters.append(streams+'concat=n=8:v=1:a=1[base][voice]')
base='base'
for i,(name,start,end) in enumerate(shots,8):
    inputs+=['-i',f'midia/{name}.mp4']
    filters.append(f'[{i}:v]format=yuva420p,fade=in:0:14:alpha=1,fade=out:{round((end-start)*fps)-15}:14:alpha=1,setpts=PTS+{start}/TB[art{i}]')
    filters.append(f'[{base}][art{i}]overlay=eof_action=pass[bg{i}]')
    base=f'bg{i}'
inputs+=['-i','midia/comunhao.wav']
filters.extend([f'[{base}]ass=edicao/titulos.ass,ass=edicao/legendas.ass,fade=out:st={duration-1.35}:d=1.27[out]', '[voice][10:a]amix=inputs=2:duration=first,volume=2,loudnorm=I=-16:TP=-1.7:LRA=9,aresample=48000,aformat=channel_layouts=stereo[mix]'])
run(*inputs,'-filter_complex',';'.join(filters),'-map','[out]','-map','[mix]','-r','24000/1001',*encoder,'-c:a','aac','-b:a','256k','-movflags','+faststart','entrega/Moises.mp4')
