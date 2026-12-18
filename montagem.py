from pathlib import Path
import json, wave, subprocess, shutil, textwrap
import numpy as np

root = Path(__file__).resolve().parent
source = next((Path.home()/'Downloads').glob('*1214262015114620*.mp4'))
ffmpeg = Path.home()/'AppData/Local/Programs/Stremio/ffmpeg.exe'
art = Path.home()/'.codex/generated_images/01a276d3-9b44-7ca0-9e08-3ae371915061'
fps = 24000/1001
for folder in ['midia','entrega','edicao']:
    Path(folder).mkdir(exist_ok=True)
for name, prefix in [('rocha','ce3c3932'),('cruz','15d23bf2')]:
    target = Path('midia',name+'.png')
    if not target.exists():
        shutil.copyfile(next(art.glob('exec-'+prefix+'*.png')),target)

def run(*args):
    subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-y',*map(str,args)],check=True)

def timecode(seconds):
    ms = round(seconds*1000)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'

def save(path, body):
    Path(path).write_text(body, encoding='utf8')

def srt(rows):
    return ''.join(f'{i}\n{timecode(a)} --> {timecode(b)}\n{line}\n\n' for i,(a,b,line) in enumerate(rows,1))

transcript=[]
for s in map(json.loads,Path('palavras.jsonl').read_text().splitlines()):
    if s:
        line=''.join(w[2] for w in s).strip()
        for old,new in [('exegeded','exegeted'),('hods himself','hides himself'),('monogonase, faeos','monogenēs theos'),('divinity of the sun','divinity of the Son'),('Nassian','Nicene'),('Burkall','Berkhof'),('begits','begets'),('begit','beget'),('and the face of the incarnate','in the face of the incarnate'),('He taught us one','He taught as one'),('in beginning.','in begetting.'),('this beginning,','this begetting,'),('tabernacle with','tabernacled with'),('Here now the word','Hear now the word')]:
            line=line.replace(old,new)
        transcript.append((s[0][0],s[-1][1],line))
save('entrega/original.en.srt',srt(transcript))
cuts=[
(270.77,280.20,1.18,'Pergunta','Abrir no rosto e sustentar a pausa antes da pergunta.'),
(248.68,270.25,1,'A fenda','Voltar à fala dirigida a Moisés. Mostrar a rocha durante Êxodo 33.'),
(299.86,317.97,1.11,'O reflexo','Retomar o púlpito e deixar o brilho se extinguir.'),
(216.03,226.38,1,'Encarnação','Contrapor a glória passageira à imagem de Deus em Cristo.'),
(1363.81,1374.72,1.14,'A cruz','A imagem da cruz acompanha a passagem do amor do Filho ao amor do Pai.'),
(1396.33,1402.82,1.19,'O amor do Pai','Voltar ao rosto para a ênfase na morte de Cristo.'),
(1443.21,1465.17,1,'Revelação','Destacar João 14,9 após a afirmação sobre o Deus invisível.'),
(1596.35,1624.50,1.10,'Comunhão','Aplicação à comunidade e resolução musical na palavra Filho.')]
edits=[]
frames=0
for start,end,zoom,label,note in cuts:
    first,last=round(start*fps),round(end*fps)
    if label in ['Encarnação','A cruz']:
        first += 4
        last += 4
    edits.append(dict(titulo=label,inicio=first,fim_exclusivo=last,timeline=frames,zoom=zoom,direcao=note))
    frames+=last-first
duration=frames/fps
save('edicao/cortes.json',json.dumps(dict(original=str(source),fps='24000/1001',cortes=edits),indent=2,ensure_ascii=False))
save('edicao/roteiro.md','# O que Moisés viu?\n\nOriginal em inglês. Tempos em horas, minutos, segundos e milissegundos.\n\n'+
     '\n\n'.join(f"## {timecode(e['timeline']/fps)} · {e['titulo']}\n\nFonte {timecode(e['inicio']/fps)} a {timecode(e['fim_exclusivo']/fps)}. Escala {e['zoom']:.0%}. {e['direcao']}" for e in edits))
def at(i,sec):
    e=edits[i]
    return (e['timeline']-e['inicio'])/fps+sec

encoder=['-c:v','h264_nvenc','-preset','hq','-rc','constqp','-qp','15','-pix_fmt','yuv420p']
for i,e in enumerate(edits):
    file=f'midia/trecho{i+1}.mp4' if i not in (3,4) else f'midia/corte{i+1}.mp4'
    if Path(file).exists():
        continue
    n=e['fim_exclusivo']-e['inicio']
    z=e['zoom']
    w,h=round(960/z)*2,round(540/z)*2
    vf=f'crop={w}:{h}:(iw-ow)*0.43:(ih-oh)*0.18,scale=1920:1080:flags=lanczos,eq=gamma=1.07:saturation=0.91:contrast=1.015,colorbalance=rm=0.025:bm=-0.035'
    af=f'aresample=48000,highpass=f=75,equalizer=f=260:t=q:w=1:g=-1.5,acompressor=threshold=0.11:ratio=2.5:attack=12:release=160:makeup=1.65,afade=t=in:d=0.023,afade=t=out:st={n/fps-.035}:d=0.035'
    print(file,flush=True)
    run('-ss',e['inicio']/fps,'-i',source,'-t',n/fps,'-vf',vf,'-af',af,*encoder,'-c:a','aac','-b:a','256k',file)
