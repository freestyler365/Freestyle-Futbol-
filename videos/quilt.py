# Síntesis de textura por "image quilting" (Efros & Freeman): rellena hacia abajo con
# bloques reales de una imagen fuente y cortes de error mínimo entre bloques.
import numpy as np
def _vpath(E):
    """camino vertical de mínimo coste en E (h,w) -> columna por fila"""
    h, w = E.shape; C = E.copy(); P = np.zeros((h, w), int)
    for i in range(1, h):
        for j in range(w):
            lo, hi = max(0, j-1), min(w, j+2)
            k = lo + np.argmin(C[i-1, lo:hi]); P[i, j] = k; C[i, j] += C[i-1, k]
    path = np.zeros(h, int); path[-1] = np.argmin(C[-1])
    for i in range(h-1, 0, -1): path[i-1] = P[i, path[i]]
    return path
def quilt_down(canvas, known, src, valid, B=96, OV=24, stride=3, rng=None, tol=1.15):
    """canvas (H,W,3) float, known (H,W) bool. Rellena lo desconocido de arriba abajo."""
    rng = rng or np.random.default_rng(0)
    H, W = known.shape; step = B-OV
    # posiciones candidatas en la fuente
    sh, sw = valid.shape
    cands = [(y, x) for y in range(0, sh-B+1, stride) for x in range(0, sw-B+1, stride)
             if valid[y:y+B, x:x+B].all()]
    assert cands, 'sin candidatos'
    if len(cands) > 1500:
        cands = [cands[i] for i in rng.choice(len(cands), 1500, replace=False)]
    D = 4                                                          # comparar a 1/4 de resolución
    small = np.stack([src[y:y+B:D, x:x+B:D] for y, x in cands]).astype(np.float32)
    ys = np.where(~known.all(1))[0]; y = max(0, ys[0]-OV)
    padH = ((H - y - B) // step + 2)*step + B; padW = ((W - B)//step + 2)*step + B
    Cp = np.zeros((y+padH, padW, 3), np.float32); Kp = np.zeros((y+padH, padW), bool)
    Cp[:H, :W] = canvas; Kp[:H, :W] = known
    while y < H:
        x = 0
        while x < W:
            T = Cp[y:y+B, x:x+B]; M = Kp[y:y+B, x:x+B].astype(np.float32)
            if M.sum() > 0:
                err = (((small - T[::D, ::D])**2).sum(-1) * M[::D, ::D]).sum((1, 2))
                ok = np.where(err <= err.min()*tol + 1e-3)[0]
            else:
                ok = np.arange(len(cands))
            cy, cx = cands[rng.choice(ok)]
            S = src[cy:cy+B, cx:cx+B]
            E = ((S - T)**2).sum(-1)
            N = ~Kp[y:y+B, x:x+B]                     # obligatorio: lo desconocido
            Mk = Kp[y:y+B, x:x+B]
            new = np.ones((B, B), bool)
            if Mk[:OV].any():                          # solape arriba: corte horizontal
                p = _vpath(E[:OV].T)                   # por columna, fila del corte
                for j in range(B): new[:p[j], j] = False
            if Mk[:, :OV].any():                       # solape izquierda: corte vertical
                p = _vpath(E[:, :OV])
                for i in range(B): new[i, :p[i]] &= False
            new |= N
            new &= (N | Mk)
            blk = Cp[y:y+B, x:x+B]; blk[new] = S[new]
            Kp[y:y+B, x:x+B] = True
            x += step
        y += step
    return Cp[:H, :W]
