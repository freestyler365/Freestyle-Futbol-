import sys, math, random, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
src = Image.open(sys.argv[1]).convert('RGB'); out = sys.argv[2]
W,H = src.size; FPS=30; SECS=6; N=FPS*SECS
A = np.asarray(src).astype(np.float32)

def bilinear(img, sx, sy):
    sx = np.clip(sx,0,W-1.001); sy = np.clip(sy,0,H-1.001)
    x0 = sx.astype(np.int32); y0 = sy.astype(np.int32); fx = (sx-x0)[...,None]; fy = (sy-y0)[...,None]
    a=img[y0,x0]; b=img[y0,x0+1]; c=img[y0+1,x0]; d=img[y0+1,x0+1]
    return (a*(1-fx)+b*fx)*(1-fy)+(c*(1-fx)+d*fx)*fy

def mask(poly, grow=9, blur=10):
    m = Image.new('L',(W,H),0); ImageDraw.Draw(m).polygon(poly,fill=255)
    m = m.filter(ImageFilter.MaxFilter(grow)).filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(m,np.float32)/255

# ball (outline circle measured on the image)
BX,BY,BR = 588,758,101
ballm = Image.new('L',(W,H),0); ImageDraw.Draw(ballm).ellipse((BX-BR-6,BY-BR-6,BX+BR+6,BY+BR+6),fill=255)
ballm = np.asarray(ballm.filter(ImageFilter.GaussianBlur(4)),np.float32)/255
# limbs: pivot, region polygon, amplitude (deg), cycles per loop, phase
limbs = [
  ((525,345), [(455,130),(660,130),(650,260),(600,350),(470,335)],          3.0, 2, 0.0),   # cuello/cabeza
  ((310,340), [(20,340),(240,290),(320,300),(335,385),(205,460),(185,545),(15,505)], 5.0, 2, 1.2),  # brazo izq
  ((650,450), [(715,515),(905,515),(1015,595),(1005,735),(880,725),(795,620)], 4.0, 2, 2.4), # brazo der
  ((470,560), [(470,445),(880,405),(955,235),(1065,225),(1075,515),(890,505),(700,525),(520,625)], 2.2, 1, 0.6), # pierna estirada
  ((95,590),  [(150,620),(330,690),(540,790),(545,955),(350,935),(240,790),(120,700)], 3.5, 1, 3.6),  # pierna doblada (desde la rodilla)
]
W_ = []
for (px,py),poly,amp,k,phi in limbs:
    m = mask(poly) * (1-ballm)
    W_.append(m)
tot = np.maximum(1, sum(W_)); W_ = [m/tot for m in W_]
yy,xx = np.mgrid[0:H,0:W].astype(np.float32)

r,g,b = A[...,0],A[...,1],A[...,2]
sky = ((b>150)&(b>r+40)&(b>g+10)).astype(np.float32); sky[int(H*0.55):]=0
skym = np.asarray(Image.fromarray((sky*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)),np.float32)/255
inner = BR-5
ball = src.crop((BX-inner,BY-inner,BX+inner,BY+inner))
bm = Image.new('L',(2*inner,2*inner),0); ImageDraw.Draw(bm).ellipse((0,0,2*inner-1,2*inner-1),fill=255)
bm = bm.filter(ImageFilter.GaussianBlur(1.5))
random.seed(3)
streaks = [(random.uniform(0,W),random.uniform(0,H*0.5),random.uniform(120,320),random.uniform(2,6)) for _ in range(14)]
leaves = [(random.uniform(0,W),random.uniform(0,H),random.uniform(4,9),random.uniform(0,6.28),random.choice([(190,200,60),(120,160,40),(220,190,70)])) for _ in range(28)]
ff = subprocess.Popen(['ffmpeg','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
  '-vf','scale=1080:-2','-c:v','libx264','-pix_fmt','yuv420p','-crf','18','-movflags','+faststart',out],stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
for i in range(N):
    t=i/N; ph=2*math.pi*t
    # body warp (inverse mapping, each limb rotates around its joint)
    sx = xx.copy(); sy = yy.copy()
    for ((px,py),poly,amp,k,phi),m in zip(limbs,W_):
        th = math.radians(amp*math.sin(ph*k+phi))
        c,s = math.cos(-th),math.sin(-th)
        dx = xx-px; dy = yy-py
        sx += m*(px + c*dx - s*dy - xx); sy += m*(py + s*dx + c*dy - yy)
    fr = Image.fromarray(np.clip(bilinear(A,sx,sy),0,255).astype(np.uint8))
    # clouds
    cl = Image.new('L',(W,H),0); d = ImageDraw.Draw(cl)
    for x0,y0,L,th_ in streaks:
        x = (x0 + t*W) % (W+400) - 200
        d.line((x,y0,x+L,y0-L*0.35),fill=110,width=int(th_))
    cl = np.asarray(cl.filter(ImageFilter.GaussianBlur(4)),np.float32)*skym
    fr = Image.composite(Image.new('RGB',(W,H),(255,255,255)),fr,Image.fromarray(cl.astype(np.uint8)))
    # spinning ball, outline untouched
    fr.paste(ball.rotate(-360*t*3, resample=Image.BICUBIC),(BX-inner,BY-inner),bm)
    # leaves
    lf = Image.new('RGBA',(W,H),(0,0,0,0)); d = ImageDraw.Draw(lf)
    for x0,y0,s,p,c in leaves:
        y=(y0+t*H)%H; x=x0+25*math.sin(ph*2+p); w=s*abs(math.cos(ph*3+p))+1.5
        d.ellipse((x-w,y-s*0.6,x+w,y+s*0.6),fill=c+(200,),outline=(30,40,10,220))
    fr = Image.alpha_composite(fr.convert('RGBA'),lf).convert('RGB')
    # gentle camera
    z=1.03+0.015*math.sin(ph); dx=8*math.sin(ph); dy=5*math.sin(ph*2)
    cw,ch=W/z,H/z; x0=(W-cw)/2+dx; y0=(H-ch)/2+dy
    fr = fr.transform((W,H),Image.EXTENT,(x0,y0,x0+cw,y0+ch),Image.BICUBIC)
    ff.stdin.write(fr.tobytes())
ff.stdin.close(); ff.wait()
