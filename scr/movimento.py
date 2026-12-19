"""Movimento subpixel de ilustrações, com espaço de leitura opcional."""
import subprocess


def frames(source, width, height, count, reverse=False, illustrated=False):
    import numpy as np

    art_width = round(width * 0.61) if illustrated else width
    art_width += art_width % 2
    sw, sh = art_width * 2, height * 2
    vertical_focus = 0.33 if illustrated else 0.50
    crop = (f'scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,'
            f'crop={sw}:{sh}:(iw-ow)*0.5:(ih-oh)*{vertical_focus}')
    raw = subprocess.check_output(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(source),
                                   '-vf', crop, '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'])
    image = np.frombuffer(raw, dtype=np.uint8).reshape(sh, sw, 3)

    x = np.arange(art_width, dtype=np.float32) + 0.5 - art_width / 2
    y = np.arange(height, dtype=np.float32) + 0.5 - height / 2
    if illustrated:
        base = np.array([16, 15, 15], dtype=np.float32)
        blend = np.clip(np.arange(art_width, dtype=np.float32) / (width * 0.18), 0, 1)
        blend = (blend * blend * (3 - 2 * blend))[None, :, None]
        canvas = np.empty((height, width, 3), dtype=np.uint8)
        canvas[:] = base

    for index in range(count):
        progress = index / max(1, count - 1)
        if reverse:
            progress = 1 - progress
        eased = progress * progress * (3 - 2 * progress)
        zoom = 1 + 0.055 * eased
        sx = sw / 2 + x * 2 / zoom - 0.5
        sy = sh / 2 + y * 2 / zoom - 0.5
        ix, iy = np.floor(sx).astype(np.int32), np.floor(sy).astype(np.int32)
        wx = (sx - ix).astype(np.float32)[None, :, None]
        wy = (sy - iy).astype(np.float32)[:, None, None]

        # Interpolação bilinear usa coordenadas fracionárias em cada quadro.
        # O recorte inteiro do zoompan causava saltos periódicos na imagem.
        top = image[iy[:, None], ix] * (1 - wx) + image[iy[:, None], ix + 1] * wx
        bottom = image[iy[:, None] + 1, ix] * (1 - wx) + image[iy[:, None] + 1, ix + 1] * wx
        sampled = top * (1 - wy) + bottom * wy
        if illustrated:
            canvas[:, width - art_width:] = np.rint(sampled * blend + base * (1 - blend)).astype(np.uint8)
            yield canvas
        else:
            yield np.rint(sampled).astype(np.uint8)


def render(source, target, width, height, rate, count, reverse=False, illustrated=False):
    """Codifica quadros animados antes de misturá-los com o vídeo do pregador."""
    temp = target.with_suffix('.working.mp4')
    args = ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
            '-s', f'{width}x{height}', '-framerate', rate, '-i', '-', '-an',
            '-c:v', 'h264_nvenc', '-preset', 'hq', '-rc', 'constqp', '-qp', '14',
            '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709',
            '-color_trc', 'bt709', '-colorspace', 'bt709', str(temp)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as encoder:
        try:
            for frame in frames(source, width, height, count, reverse, illustrated):
                encoder.stdin.write(frame.tobytes())
        finally:
            encoder.stdin.close()
        if encoder.wait():
            raise ValueError(f'Erro ao renderizar o movimento de {source.name}')
    temp.replace(target)
