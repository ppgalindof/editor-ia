"""Recorte vertical local de um vídeo Tomoteros."""
from fractions import Fraction
import math
import os
from pathlib import Path
import re
from textwrap import wrap

from editor import command, probe, validate


def video_path(path):
    """Pass long Windows filenames to FFmpeg and FFprobe in extended form."""
    if os.name!='nt':
        return path
    absolute=str(Path(path).absolute())
    if len(absolute)<260 or absolute.startswith('\\\\?\\'):
        return path
    if absolute.startswith('\\\\'):
        return Path('\\\\?\\UNC\\'+absolute[2:])
    return Path('\\\\?\\'+absolute)


def resolve_opening_lines(phrase):
    """Fit the spoken anchor into up to three lines on a portrait canvas."""
    sentences=re.split(r'(?<=[.!?])\s+', ' '.join(phrase.split()))
    return [line for sentence in sentences for line in wrap(sentence,22,break_long_words=False)][:3]


def normalize_short_audio(source,output,lufs):
    """Bring the voice to the editorial target without re-encoding the picture."""
    command('ffmpeg','-nostdin','-v','error','-y','-i',video_path(source),'-map','0:v:0','-map','0:a:0',
            '-c:v','copy','-af',f'loudnorm=I={lufs:g}:TP=-2:LRA=9','-c:a','aac',
            '-b:a','192k','-ar','48000','-ac','2','-movflags','+faststart',video_path(output))


def short_title(anchor, fallback):
    first=re.split(r'(?<=[.!?])\s+', ' '.join(anchor.split()),maxsplit=1)[0]
    return first if first.endswith('?') and 2<=len(first.split()) and len(first)<=80 else fallback


def opening_card(path, phrase, still=False):
    """Animated mobile-safe opening phrase from the original spoken anchor."""
    clean=' '.join(phrase.split()).replace('{','').replace('}','').replace('\\','')
    lines=wrap(clean,width=28,break_long_words=False)
    if not lines or len(lines)>3:
        raise ValueError('Escolha uma frase de abertura curta para o Short.')
    text=r'\N'.join(lines)
    dialogue=(rf'Dialogue: 0,0:00:00.00,0:00:01.00,Hook,,0,0,0,,{{\an8\pos(520,1400)}}{text}' if still
              else rf'Dialogue: 0,0:00:00.15,0:00:03.50,Hook,,0,0,0,,{{\an8\move(520,310,520,290,0,350)\fad(200,250)}}{text}')
    path.write_text('''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,Georgia,62,&H00DDEBF2,&H00FFFFFF,&H000F0F0F,&H80101010,0,0,0,0,100,100,0,0,1,3,2,8,90,130,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
''' + dialogue+'\n',encoding='utf8')


def short_cover(source,output,length,title,ass,frame_at=None):
    """Use a clean frame after the opening card and a short, separate headline."""
    if frame_at is None:
        frame_at=min(3.8,length/2)
    elif type(frame_at) not in (int,float) or not 0<=frame_at<length:
        raise ValueError('O tempo da capa do Short deve estar dentro do vídeo.')
    filters=['eq=brightness=0.035']
    if 2<=len(title.split())<=5:
        opening_card(ass,title,still=True)
        filters.append(f'ass={ass.as_posix()}')
    draft=output.with_suffix('.working.jpg')
    command('ffmpeg','-nostdin','-v','error','-y','-ss',frame_at,'-i',source,
            '-vf',','.join(filters),'-frames:v','1','-q:v','2',draft)
    draft.replace(output)


def crop_size(width, height):
    """Maior recorte inteiro 9:16 compatível com YUV 4:2:0."""
    factor = 2 * min(width // 18, height // 32)
    if not factor:
        raise ValueError('Resolução insuficiente para o recorte vertical.')
    return 9 * factor, 16 * factor


def validate_short(file):
    file=video_path(file)
    _, _, duration = probe(file)
    if not 0 < duration <= 60:
        raise ValueError(f'O Short deve ter até 60 segundos ({duration:.3f}s).')
    validate(file, aspect=(9, 16))


def render_short(source, name, start, end, focus_x=0.5, focus_y=0.5, ass=None,output_dir=Path('exports')):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
        raise ValueError('Nome de exportação inválido.')
    target = Path(output_dir) / f'{name}.mp4'
    if target.exists():
        raise ValueError('MP4 já existe. Use outro nome para a revisão.')
    video, audio, duration = probe(source)
    if not video or not audio or not 0 <= start < end <= duration or end - start > 60:
        raise ValueError('Selecione um trecho com áudio e vídeo de até 60 segundos dentro da fonte.')
    if not (0 <= focus_x <= 1 and 0 <= focus_y <= 1):
        raise ValueError('O foco deve estar entre 0 e 1.')
    fps = Fraction(video['avg_frame_rate'])
    if fps not in (Fraction(30), Fraction(30000, 1001)) or Fraction(video['r_frame_rate']) != fps:
        raise ValueError('Adapte a montagem à taxa de quadros da fonte.')
    if video.get('color_transfer') in ('smpte2084', 'arib-std-b67'):
        raise ValueError('Adapte a montagem à faixa dinâmica da fonte.')

    width, height = crop_size(video['width'], video['height'])
    x = 2 * round((video['width'] - width) * focus_x / 2)
    y = 2 * round((video['height'] - height) * focus_y / 2)
    filters = f'crop={width}:{height}:{x}:{y},scale=1080:1920:flags=lanczos,setsar=1'
    if ass is not None:
        # O arquivo de gráficos fica na pasta de trabalho, com nome simples.
        if ass.is_absolute() or not ass.is_file() or not re.fullmatch(r'[\w/.-]+\.ass', ass.as_posix()):
            raise ValueError('Indique um arquivo ASS existente em caminho relativo, com nome simples.')
        filters += f',ass={ass.as_posix()}'
    # Reserva um quadro próximo do limite para que a duração do contêiner,
    # incluindo a última amostra AAC, continue dentro dos 60 segundos.
    clip_duration = min(end-start, float((math.floor(60*fps)-1)/fps))
    target.parent.mkdir(exist_ok=True)
    temp = target.with_suffix('.working.mp4')
    command('ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', start, '-i', source,
            '-t', f'{clip_duration:.6f}', '-vf', filters, '-map', '0:v:0', '-map', '0:a:0',
            '-c:v', 'h264_nvenc', '-preset', 'hq', '-rc', 'constqp', '-qp', '18',
            '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-r', f'{fps.numerator}/{fps.denominator}',
            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
            '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '192k',
            '-movflags', '+faststart', temp)
    validate_short(temp)
    temp.rename(target)
    print(target)
