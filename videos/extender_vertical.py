import numpy as np, random
from PIL import Image, ImageDraw, ImageFilter
def build(src, TOP=450, BOT=170):
    A=np.asarray(src,np.float32); H,W=A.shape[:2]; H2=H+TOP+BOT
    C=np.zeros((H2,W,3),np.float32); C[TOP:TOP+H]=A
    # cielo: continuar cada columna hacia arriba, fundiendo hacia azul profundo
    edge=np.median(A[8:20],axis=0)             # (W,3)
    xs=np.arange(W)
    trunk=(xs>950)&~((edge[:,2]>edge[:,0]+60)&(edge[:,2]>150))
    trunk[:1000]=False
    skycol=np.where(((edge[:,2]>edge[:,0]+60)&(edge[:,2]>150)&(edge[:,0]<70)&(np.arange(W)>12))[:,None],edge,np.nan)
    # columnas de nube/borde -> color de cielo interpolado
    for c in range(3):
        v=skycol[:,c]; ok=~np.isnan(v); skycol[:,c]=np.polyval(np.polyfit(xs[ok],v[ok],2),xs)
    skycol=np.asarray(Image.fromarray(np.clip(skycol[None],0,255).astype(np.uint8)).filter(ImageFilter.BoxBlur(12)),np.float32)[0]
    seam=edge.copy()
    deep=np.array([22,112,218],np.float32)
    for k in range(TOP):
        d=k/TOP                                # 0 en la unión, 1 arriba
        f=min(1,d*1.3)**1.2
        g=min(1,k/12)                          # deja 25px para pasar del borde real al cielo limpio
        e=seam*(1-g)+skycol*g
        row=e*(1-f)+(deep*(1-0.12*d))*f
        row[trunk]=edge[trunk]*(1-0.15*d)      # el tronco sigue hasta arriba
        C[TOP-1-k]=row
    # textura y nubes estilo cómic
    sky=Image.fromarray(np.clip(C[:TOP],0,255).astype(np.uint8))
    blurred=sky.filter(ImageFilter.GaussianBlur(3))
    sky=Image.fromarray(np.asarray(blurred))
    cl=Image.new('L',sky.size,0); d=ImageDraw.Draw(cl); random.seed(7)
    import math
    for _ in range(11):
        x=random.uniform(-150,W-100); y=random.uniform(60,TOP-60); L=random.uniform(220,480)
        ang=math.radians(random.uniform(18,28)); ux,uy=math.cos(ang),-math.sin(ang); nx,ny=-uy,ux
        for j in range(random.randint(2,4)):
            ox=x+j*random.uniform(-30,40); oy=y+j*random.uniform(10,22); LL=L*random.uniform(0.5,1.0); T=random.uniform(6,16)
            pts=[]
            for q in range(21):
                u=q/20; w=T*math.sin(math.pi*u)**0.7*(1-0.5*u)
                pts.append((ox+ux*LL*u+nx*w, oy+uy*LL*u+ny*w))
            for q in range(20,-1,-1):
                u=q/20; w=T*0.25*math.sin(math.pi*u)
                pts.append((ox+ux*LL*u-nx*w, oy+uy*LL*u-ny*w))
            d.polygon(pts,fill=random.randint(170,240))
    cl=cl.filter(ImageFilter.GaussianBlur(1.2))
    fade=np.clip((TOP-np.arange(TOP))/120,0,1)[:,None]       # sin nubes justo en la unión
    cla=(np.asarray(cl,np.float32)*fade).astype(np.uint8)
    sky=Image.composite(Image.new('RGB',sky.size,(235,248,255)),sky,Image.fromarray(cla))
    S=np.asarray(sky,np.float32)
    w=np.clip(np.arange(TOP)[::-1]/40,0,1)[:,None,None]      # fundir suave en los 40px de la unión
    C[:TOP]=S*w+C[:TOP]*(1-w)
    # césped: espejo de la franja inferior (sin banco), un poco más oscuro
    band=A[H-BOT:][::-1]
    g=np.linspace(1,0.85,BOT)[:,None,None]
    C[TOP+H:]=band*g
    return C, TOP
if __name__=='__main__':
    src=Image.open('src.webp').convert('RGB'); C,_=build(src)
    Image.fromarray(np.clip(C,0,255).astype(np.uint8)).resize((360,640)).save('ext.png')
