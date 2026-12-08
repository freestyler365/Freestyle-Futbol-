# Extiende la ilustración a 9:16 centrada: cielo arriba (con nubes y tronco reales copiados) y césped abajo.
import numpy as np, random
from PIL import Image, ImageFilter
def build(src):
    A = np.asarray(src, np.float32).copy(); H, W = A.shape[:2]
    A[0:6] = A[6]                                        # quita el filo claro del borde superior
    A[-6:] = A[-7]
    H2 = round(W*16/9); TOP = (H2-H)//2; BOT = H2-H-TOP
    C = np.zeros((H2, W, 3), np.float32); C[TOP:TOP+H] = A
    yy = np.arange(TOP)[:, None, None]
    # 1) cielo liso: color del cielo real arriba, un poco más profundo hacia arriba
    sky0 = np.array([30, 130, 230], np.float32); sky1 = np.array([22, 108, 214], np.float32)
    d = (TOP-1-yy)/TOP                                  # 0 junto a la imagen, 1 arriba
    sky = sky0*(1-d) + sky1*d
    sky = np.broadcast_to(sky, (TOP, W, 3)).copy()
    # 2) nubes reales copiadas del original (máscara por blancura)
    def cloud_layer(box, flip):
        p = A[box[1]:box[3], box[0]:box[2]].copy()
        p = np.asarray(Image.fromarray(p.astype(np.uint8)).resize((int(p.shape[1]*1.4), int(p.shape[0]*1.4)), Image.LANCZOS), np.float32)
        a = np.clip((p[..., 0]-70)/90, 0, 1) * (p[..., 2] > 190)
        a = np.asarray(Image.fromarray((a*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)), np.float32)/255
        hh, ww = a.shape
        wy = np.clip(np.minimum(np.arange(hh), hh-1-np.arange(hh))/10, 0, 1)
        wx = np.clip(np.minimum(np.arange(ww), ww-1-np.arange(ww))/10, 0, 1)
        a = a*np.outer(wy, wx)
        if flip: p, a = p[:, ::-1], a[:, ::-1]
        return p, a
    for box, (x, y), flip in [((170, 135, 320, 300), (20, 10), False),
                              ((170, 135, 320, 300), (560, 30), True),
                              ((170, 135, 320, 300), (330, 90), False)]:
        p, a = cloud_layer(box, flip); h, w = a.shape
        h = min(h, TOP-y); w = min(w, W-x)
        reg = sky[y:y+h, x:x+w]
        sky[y:y+h, x:x+w] = reg*(1-a[:h, :w, None]) + p[:h, :w]*a[:h, :w, None]
    # continúa en diagonal las nubes cortadas por el borde superior (como trazos que se afinan)
    r0 = A[6]; c0 = np.clip((r0[:, 0]-60)/90, 0, 1)
    L = 90
    for k in range(1, L):
        sh = int(round(k*2.2))
        cr = np.roll(c0, sh); rr = np.roll(r0, sh, axis=0); cr[:sh] = 0
        thr = (k/L)**0.9
        al = np.clip((cr - thr)/0.15, 0, 1)
        y = TOP-k
        sky[y] = sky[y]*(1-al[:, None]) + rr*al[:, None]
    # 3) tronco: corteza real repetida (espejo) y desplazada para seguir su inclinación
    X0 = 990; P = 235
    lum = A[..., :3].mean(-1)
    edges = []
    for r in range(6, P):
        xs_ = np.where(lum[r, X0:] < 60)[0]
        edges.append((r, X0 + xs_[0]) if len(xs_) else None)
    pts = np.array([e for e in edges if e is not None], np.float32)
    s_, _ = np.polyfit(pts[:, 0], pts[:, 1], 1)          # px por fila (inclinación)
    for k in range(1, TOP+1):
        q = (k-1) % (2*P); r = q if q < P else 2*P-1-q   # espejo continuo
        shift = -s_*k - s_*r
        xsrc = np.arange(W) - shift
        valid = (xsrc >= X0) & (xsrc <= W-1)
        xi = np.clip(np.floor(xsrc).astype(int), 0, W-2); fx = np.clip(xsrc-xi, 0, 1)[:, None]
        src_row = A[r, xi]*(1-fx) + A[r, xi+1]*fx
        bark = (src_row[:, :3].mean(-1) < 200) & (src_row[:, 2] < src_row[:, 0]+60) & valid
        m = np.asarray(Image.fromarray((bark*255).astype(np.uint8)[None]).filter(ImageFilter.BoxBlur(1)), np.float32)[0]/255
        sky[TOP-k] = sky[TOP-k]*(1-m[:, None]) + src_row*m[:, None]
    # suaviza la transición de color justo en la unión
    w = np.clip((np.arange(TOP)-(TOP-6))/6, 0, 1)[:, None, None]
    sky = sky*(1-w) + A[0:1]*w
    C[:TOP] = sky
    # 5) césped: textura real estirada (más cerca = más grande), fundida con el borde
    F = 50
    band = A[1250:1400]
    bim = Image.fromarray(np.clip(band, 0, 255).astype(np.uint8)).resize((W, BOT+F), Image.LANCZOS)
    g = np.asarray(bim, np.float32) * np.linspace(1, 0.9, BOT+F)[:, None, None]
    C[TOP+H:] = g[F:]
    al = np.linspace(0, 1, F)[:, None, None]
    C[TOP+H-F:TOP+H] = C[TOP+H-F:TOP+H]*(1-al) + g[:F]*al
    return C, TOP
if __name__ == '__main__':
    src = Image.open('src.webp').convert('RGB'); C, _ = build(src)
    im = Image.fromarray(np.clip(C, 0, 255).astype(np.uint8)); im.resize((360, 640)).save('ext2.png'); im.crop((0, 0, 1136, 700)).resize((568, 350)).save('ext2_top.png')
