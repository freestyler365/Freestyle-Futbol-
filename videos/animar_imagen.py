import sys, math, random, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
src = Image.open(sys.argv[1]).convert('RGB'); out = sys.argv[2]
W,H = src.size; FPS=30; N=FPS*6
a = np.asarray(src).astype(np.float32)
# sky mask: blue-ish pixels in upper part
r,g,b = a[...,0],a[...,1],a[...,2]
sky = ((b>150)&(b>r+40)&(b>g+10)).astype(np.float32)
sky[int(H*0.55):] = 0
skym = Image.fromarray((sky*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
# ball
cx,cy,R = 574,756,86
ball = src.crop((cx-R,cy-R,cx+R,cy+R))
bm = Image.new('L',(2*R,2*R),0); ImageDraw.Draw(bm).ellipse((3,3,2*R-3,2*R-3),fill=255)
bm = bm.filter(ImageFilter.GaussianBlur(2))
random.seed(3)
streaks = [(random.uniform(0,W),random.uniform(0,H*0.5),random.uniform(120,320),random.uniform(2,6),random.uniform(0.6,1.4)) for _ in range(14)]
leaves = [(random.uniform(0,W),random.uniform(0,H),random.uniform(4,9),random.uniform(0,6.28),random.choice([(190,200,60),(120,160,40),(220,190,70)])) for _ in range(28)]
ff = subprocess.Popen(['ffmpeg','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
  '-vf','scale=1080:-2','-c:v','libx264','-pix_fmt','yuv420p','-crf','18','-movflags','+faststart',out],stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
for i in range(N):
    t = i/N; ph = 2*math.pi*t
    fr = src.copy()
    # drifting cloud streaks in sky (wrap -> seamless loop)
    cl = Image.new('L',(W,H),0); d = ImageDraw.Draw(cl)
    for x0,y0,L,th,sp in streaks:
        x = (x0 + t*W*round(sp)) % (W+400) - 200; y = y0 - (x-x0)*0.35*0 
        d.line((x,y,x+L,y-L*0.35),fill=110,width=int(th))
    cl = cl.filter(ImageFilter.GaussianBlur(4))
    cl = Image.fromarray((np.asarray(cl,np.float32)*np.asarray(skym,np.float32)/255).astype(np.uint8))
    fr = Image.composite(Image.new('RGB',(W,H),(255,255,255)),fr,cl)
    # spinning ball
    rb = ball.rotate(-360*t*3, resample=Image.BICUBIC)
    fr.paste(rb,(cx-R,cy-R),bm)
    # motion arcs behind the ball
    arc = Image.new('L',(W,H),0); d = ImageDraw.Draw(arc)
    for k in range(3):
        s = (ph*3 + k*2.1)
        al = int(140*(0.5+0.5*math.sin(s)))
        rr = R+14+k*12
        st = (math.degrees(s)*2)%360
        d.arc((cx-rr,cy-rr,cx+rr,cy+rr),st,st+70,fill=al,width=4)
    arc = arc.filter(ImageFilter.GaussianBlur(1.5))
    fr = Image.composite(Image.new('RGB',(W,H),(255,255,255)),fr,arc)
    # falling leaves (seamless loop)
    lf = Image.new('RGBA',(W,H),(0,0,0,0)); d = ImageDraw.Draw(lf)
    for x0,y0,s,p,c in leaves:
        y = (y0 + t*H) % H; x = x0 + 25*math.sin(ph*2+p)
        w = s*abs(math.cos(ph*3+p))+1.5
        d.ellipse((x-w,y-s*0.6,x+w,y+s*0.6),fill=c+(200,),outline=(30,40,10,220))
    fr = Image.alpha_composite(fr.convert('RGBA'),lf).convert('RGB')
    # gentle camera: breathing zoom + sway + sun flicker
    z = 1.04 + 0.025*math.sin(ph); dx = 12*math.sin(ph); dy = 8*math.sin(ph*2)
    cw,ch = W/z,H/z; x0 = (W-cw)/2+dx; y0 = (H-ch)/2+dy
    fr = fr.transform((W,H),Image.EXTENT,(x0,y0,x0+cw,y0+ch),Image.BICUBIC)
    arr = np.asarray(fr,np.float32)*(1+0.03*math.sin(ph*2))
    ff.stdin.write(np.clip(arr,0,255).astype(np.uint8).tobytes())
ff.stdin.close(); ff.wait()
