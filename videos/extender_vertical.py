# Extiende la ilustración a 9:16 centrada con cielo y césped sintetizados a partir de la propia imagen.
import numpy as np
from PIL import Image, ImageFilter
from quilt import quilt_down
def build(src):
    A = np.asarray(src, np.float32).copy(); H, W = A.shape[:2]
    H2 = round(W*16/9); TOP = (H2-H)//2; BOT = H2-H-TOP
    C = np.zeros((H2, W, 3), np.float32); C[TOP:TOP+H] = A
    K = np.zeros((H2, W), bool); K[TOP+8:TOP+H-12] = True     # los bordes de la imagen vienen corridos
    r, g, b = A[..., 0], A[..., 1], A[..., 2]
    # ---- cielo (se sintetiza hacia arriba: volteo vertical, quilting hacia abajo, volteo de vuelta)
    skyv = (b > 170) & ((b > r+60) | ((r > 120) & (g > 170)))
    skyv[260:] = False; skyv[:, 990:] = False
    up = quilt_down(C[::-1].copy(), K[::-1].copy(), A[::-1].copy(), skyv[::-1].copy(), B=90, OV=26,
                    rng=np.random.default_rng(4))[::-1]
    C[:TOP+60] = up[:TOP+60]
    # restaurar el tronco original que el relleno pudo pisar
    barkA = (A[:80].mean(-1) < 200) & (A[:80, :, 2] < A[:80, :, 0]+60); barkA[:, :990] = False
    barkA = np.asarray(Image.fromarray((barkA*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1)), np.float32)[..., None]/255
    C[TOP:TOP+80] = C[TOP:TOP+80]*(1-barkA) + A[:80]*barkA
    # alisar el azul liso (quita parches de tono distinto), conservando las nubes
    R = TOP+40
    reg = C[:R]
    plain = (reg[..., 2] > reg[..., 0]+110) & (reg[..., 0] < 90)
    pm = np.asarray(Image.fromarray((plain*255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(2)), np.float32)[..., None]/255
    big = np.asarray(Image.fromarray(np.clip(reg, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(70)), np.float32)
    big2 = np.asarray(Image.fromarray(np.clip(big, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(70)), np.float32)
    # el azul liso de referencia: color medio de los píxeles lisos por fila, suavizado
    rowmean = np.array([reg[i][plain[i]].mean(0) if plain[i].sum() > 50 else [np.nan]*3 for i in range(R)])
    for c in range(3):
        v = rowmean[:, c]; ok = ~np.isnan(v); rowmean[:, c] = np.polyval(np.polyfit(np.where(ok)[0], v[ok], 2), np.arange(R))
    flat = np.broadcast_to(rowmean[:, None, :], reg.shape)
    w = np.clip((np.arange(R)-(TOP-20))/50, 0, 1)[:, None, None]      # cerca de la imagen, respetar el original
    target = flat*(1-w) + reg*w
    C[:R] = reg*(1-pm) + target*pm
    # tronco: corteza real repetida siguiendo su inclinación
    X0 = 990; P = 235; lum = A.mean(-1); pts = []
    for rr in range(8, P):
        xs_ = np.where(lum[rr, X0:] < 60)[0]
        if len(xs_): pts.append((rr, X0+xs_[0]))
    pts = np.array(pts, np.float32); s_ = np.polyfit(pts[:, 0], pts[:, 1], 1)[0]
    for k in range(-8, TOP+1):
        q = (k-1) % (2*P); rr = q if q < P else 2*P-1-q
        if k <= 0: rr = -k + 8 - 1 if False else 8
        shift = -s_*k - s_*rr
        xsrc = np.arange(W) - shift; valid = (xsrc >= X0) & (xsrc <= W-1)
        xi = np.clip(np.floor(xsrc).astype(int), 0, W-2); fx = np.clip(xsrc-xi, 0, 1)[:, None]
        row = A[rr, xi]*(1-fx) + A[rr, xi+1]*fx
        bark = (row.mean(-1) < 200) & (row[:, 2] < row[:, 0]+60) & valid
        m = np.asarray(Image.fromarray((bark*255).astype(np.uint8)[None]).filter(ImageFilter.BoxBlur(1)), np.float32)[0]/255
        C[TOP-k] = C[TOP-k]*(1-m[:, None]) + row*m[:, None]
    # ---- césped: textura real ampliada (más cerca = más grande)
    S = 1.35
    g0 = Image.fromarray(A[1215:1395, 70:1100].astype(np.uint8))
    g0 = np.asarray(g0.resize((int(g0.width*S), int(g0.height*S)), Image.LANCZOS), np.float32)
    gv = np.ones(g0.shape[:2], bool)
    Kg = K.copy(); Kg[:TOP+8] = True
    down = quilt_down(C, Kg, g0, gv, B=120, OV=40, rng=np.random.default_rng(2))
    C[TOP+H-60:] = down[TOP+H-60:]
    C[TOP+H:] *= np.linspace(1, 0.9, BOT)[:, None, None]
    return C, TOP
if __name__ == '__main__':
    import time; t = time.time()
    C, _ = build(Image.open('src.webp').convert('RGB'))
    print('t', time.time()-t)
    im = Image.fromarray(np.clip(C, 0, 255).astype(np.uint8)); im.save('ext3.png')
    im.crop((0, 0, 1136, 600)).resize((757, 400)).save('e3_top.png'); im.crop((0, 1500, 1136, 2020)).resize((757, 346)).save('e3_bot.png')
