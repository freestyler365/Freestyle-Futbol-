# Anima SOLO el balón: gira en su sitio, con desenfoque de movimiento.
import sys, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
src = Image.open(sys.argv[1]).convert('RGB'); out = sys.argv[2]
A = np.asarray(src, np.float32); H, W = A.shape[:2]
BX, BY, BR = 586, 757, 104           # centro y radio del balón (con su borde negro)
FPS, SECS, HJ = 30, 6, 0             # sin bote: solo gira
N = FPS*SECS; SUB = 6                  # sub-muestras para motion blur

def disc(cx, cy, r, blur, size=(W, H)):
    m = Image.new('L', size, 0); ImageDraw.Draw(m).ellipse((cx-r, cy-r, cx+r, cy+r), fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur)) if blur else m

# --- fondo limpio: rellenar detrás del balón con follaje de abajo, igualando color
m = np.asarray(disc(BX, BY+5, BR+5, 2), np.float32)[..., None]/255
patch = np.roll(A, -225, axis=0)
ring = (np.asarray(disc(BX, BY, BR+30, 0)) > 0) & ~(np.asarray(disc(BX, BY, BR+8, 0)) > 0)
for c in range(3):
    p, t = patch[..., c], A[..., c]
    patch[..., c] = (p-p[ring].mean())*(t[ring].std()/p[ring].std())+t[ring].mean()
plate = Image.fromarray(np.clip(A*(1-m)+patch*m, 0, 255).astype(np.uint8))

# --- sprite del balón: textura interior que gira + borde fijo + luz fija
S = 2*BR
crop = src.crop((BX-BR, BY-BR, BX+BR, BY+BR))
inner_r = BR-6
inner_m = disc(BR, BR, inner_r, 1, (S, S))
outer_m = disc(BR, BR, BR, 1, (S, S))
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
d = np.hypot(xx-BR, yy-BR)/BR
lx, ly = (xx-BR*0.55)/BR, (yy-BR*0.5)/BR
light = np.clip(1.0 - 0.9*np.hypot(lx, ly), 0, 1)**2           # brillo arriba-izq
shade = np.clip(np.hypot(xx-BR*0.65, yy-BR*0.7)/BR - 0.55, 0, 1)  # sombra abajo-der
def sprite(angle, sx=1.0, sy=1.0):
    tex = crop.rotate(angle, resample=Image.BICUBIC)
    spr = crop.copy(); spr.paste(tex, (0, 0), inner_m)
    a = np.asarray(spr, np.float32)
    a = a*(1-0.45*shade[..., None]) + 255*0.18*light[..., None]
    spr = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGBA')
    spr.putalpha(outer_m)
    if sx != 1 or sy != 1:
        spr = spr.resize((round(S*sx), round(S*sy)), Image.BICUBIC)
    return spr

def state(t):
    """t en [0,1) del loop -> (dy, ángulo, squash x, squash y)"""
    ang = 360*3*t                          # 3 vueltas exactas por loop (sin salto)
    return 0.0, ang, 1.0, 1.0

base = np.asarray(plate, np.float32)
from extender_vertical import build
CANVAS, TOP = build(src); H2 = CANVAS.shape[0]
ff = subprocess.Popen(['ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H2}', '-r', str(FPS), '-i', '-',
    '-vf', 'scale=1080:1920:flags=lanczos', '-c:v', 'libx264', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-crf', '16',
    '-movflags', '+faststart', out], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
pad = HJ+20
y0 = BY-BR-pad; region = (BX-BR-20, y0, BX+BR+20, BY+BR+20)
for i in range(N):
    acc = np.zeros((region[3]-region[1], region[2]-region[0], 3), np.float32)
    bg = plate.crop(region)
    for s in range(SUB):
        t = (i + (s/SUB - 0.5)*0.45) / N       # obturador de 162°
        dy, ang, sx, sy = state(t % 1.0)
        spr = sprite(ang, sx, sy)
        fr = bg.copy()
        cx = BX - region[0]; cy = BY + dy - region[1]
        fr.paste(spr, (round(cx - spr.width/2), round(cy + BR - spr.height)), spr)  # aplasta contra el punto de toque
        acc += np.asarray(fr, np.float32)
    frame = base.copy()
    frame[region[1]:region[3], region[0]:region[2]] = acc/SUB
    # solo cambia la zona del balón; el resto del lienzo es fijo
    CANVAS[TOP+200:TOP+H-200] = frame[200:H-200]
    ff.stdin.write(np.clip(CANVAS, 0, 255).astype(np.uint8).tobytes())
ff.stdin.close(); ff.wait()
