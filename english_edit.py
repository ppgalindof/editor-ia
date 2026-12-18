from pathlib import Path
import json
import shutil
import subprocess
import sys

ffmpeg = Path.home() / 'AppData/Local/Programs/Stremio/ffmpeg.exe'
rate = '24000/1001'
fps = 24000/1001
assets = Path('english/assets')
refs = Path('referencias-visuais')
assets.mkdir(parents=True, exist_ok=True)
refs.mkdir(exist_ok=True)
images = Path.home()/'.codex/generated_images/01a276d3-9b44-7ca0-9e08-3ae371915061'
stills = {'moses':'defdf799','light':'d1ed85ea','bread':'6e91563c','upper-room':'b07fa730',
          'sinai':'rocha.png','cross':'cruz.png'}
for name, key in stills.items():
    path = refs / (name+'.png')
    if not path.exists():
        original = Path('midia',key) if key.endswith('.png') else next(images.glob('exec-'+key+'*.png'))
        shutil.copyfile(original,path)

def render(*args):
    subprocess.run([ffmpeg,'-v','error','-y',*map(str,args)],check=True)

encoder=['-c:v','h264_nvenc','-preset','hq','-rc','constqp','-qp','14','-pix_fmt','yuv420p']
shots = [
    ('sinai',9.0,19.7,1),
    ('moses',18.3,31.8,-1),
    ('light',34.4,46.4,1),
    ('cross',59.1,71.4,-1),
    ('upper-room',90.0,99.9,1),
    ('bread',115.2,127.04,-1)]
cuts=json.loads(Path('edicao/cortes.json').read_text(encoding='utf8'))['cortes']
files=['trecho1','trecho2','trecho3','corte4','corte5','trecho6','trecho7','trecho8']
def plates():
    for name,a,b,direction in shots:
        out=assets/(name+'.mp4')
        if out.exists():
            continue
        n=round(b*fps)-round(a*fps)
        print(name,flush=True)
        sign='1-' if direction<0 else ''
        zoom=f'1.01+0.055*({sign}on/{n})'
        movement=f"scale=5760:3240,zoompan=z='{zoom}':x='(iw-iw/zoom)*0.67':y='(ih-ih/zoom)*0.46':d={n}:s=1920x1080:fps={rate}"
        render('-i',refs/(name+'.png'),'-vf',movement,*encoder,out)

def assemble():
    inputs=[]
    nodes=[]
    for i,name in enumerate(files):
        inputs+=['-i','midia/'+name+'.mp4']
        nodes.append(f'[{i}:v]setpts=PTS-STARTPTS[c{i}]')
    nodes.append(''.join(f'[c{i}]' for i in range(8))+'concat=n=8:v=1:a=0,settb=1/24000,setpts=N*1001[base]')
    last='base'
    for i,(name,a,b,direction) in enumerate(shots,8):
        start=round(a*fps)
        n=round(b*fps)-start
        inputs+=['-i',assets/(name+'.mp4')]
        # Feather a travelling diagonal edge, then reverse its direction on exit.
        u='(X/W*0.8+Y/H*0.2)' if direction>0 else '(1-X/W*0.8-Y/H*0.2)'
        enter=f'(N/26*1.9-{u})/0.9'
        leave='1' if name in ('sinai','bread') else f'(({n}-1-N)/25*1.9-1+{u})/0.9'
        if name=='sinai':
            leave=f'({n}-1-N)/3'
        mask=f"nullsrc=s=240x136:r={rate},trim=end_frame={n},format=gray,geq=lum='255*clip(min({enter},{leave}),0,1)',scale=1920:1080[mask{i}]"
        nodes.append(mask)
        nodes.append(f'[{i}:v]format=yuva420p[plate{i}]')
        nodes.append(f'[plate{i}][mask{i}]alphamerge,settb=1/24000,setpts=(N+{start})*1001[art{i}]')
        nodes.append(f'[{last}][art{i}]overlay=eof_action=pass[bg{i}]')
        last=f'bg{i}'
    nodes.append(f'[{last}]fade=out:st=125.52:d=1.44[clean]')
    render(*inputs,'-filter_complex',';'.join(nodes),'-map','[clean]','-r',rate,*encoder,assets/'illustrated.mp4')

if __name__=='__main__':
    plates()
    assemble()
