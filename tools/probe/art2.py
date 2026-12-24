import json,random,io,base64,concurrent.futures as cf,urllib.request
from PIL import Image,ImageDraw
import numpy as np
from scipy import ndimage as nd
src=open('tools/probe/art.py').read().split("TOL=14")[0]; exec(src)
N=128;MOST=0.10;KEEP=0.45
def cells(im):
    a=np.asarray(im).astype(int);h,w,_=a.shape
    ys=((np.arange(N)*2+1)*h//(2*N));xs=((np.arange(N)*2+1)*w//(2*N))
    return a[ys][:,xs]
def bars(g):
    mask=np.zeros((N,N),bool);kinds=set()
    for y,x in ((0,0),(0,N-1),(N-1,0),(N-1,N-1)):
        c=g[y,x];hi,lo=c.max(),c.min()
        if hi-lo>14: continue
        if lo>=165: tol=8
        elif hi<=45: tol=4
        else: continue
        yy=slice(0,3) if y==0 else slice(N-3,N);xx=slice(0,3) if x==0 else slice(N-3,N)
        near=np.abs(g-c).max(axis=2)<=tol
        if not near[yy,xx].all(): continue
        mask|=near;kinds.add('white' if lo>=246 else 'gray' if lo>=165 else 'dark')
    if not kinds: return mask,kinds
    lab,_=nd.label(mask)
    e=np.unique(np.concatenate([lab[0],lab[-1],lab[:,0],lab[:,-1]]));e=e[e>0]
    return np.isin(lab,e),kinds
def fit(mask):
    t,b,l,r=0,N,0,N
    while True:
        f=[mask[t,l:r].mean(),mask[b-1,l:r].mean(),mask[t:b,l].mean(),mask[t:b,r-1].mean()]
        k=int(np.argmax(f))
        if f[k]<=MOST: break
        if k<2 and b-t<=N*KEEP or k>1 and r-l<=N*KEEP: return None
        if k==0:t+=1
        elif k==1:b-=1
        elif k==2:l+=1
        else:r-=1
    # one more cell for the soft edge
    return t+(t>0),b-(b<N),l+(l>0),r-(r<N)
groups={}
for i,m in ims.items():
    if m is None: continue
    g=cells(m);mask,kinds=bars(g)
    if not kinds: k='none'; box=(0,N,0,N)
    else:
        box=fit(mask)
        k='+'.join(sorted(kinds)) if box else 'gave-up'
        if box==(0,N,0,N): k='nocut'
    groups.setdefault(k,[]).append((i,box or (0,N,0,N)))
S=130
def show(name,l):
    W=12;H=(len(l)+W-1)//W
    sheet=Image.new('RGB',(W*S,H*S),'magenta');d=ImageDraw.Draw(sheet)
    for k,(i,(t,b,le,r)) in enumerate(l):
        q=(S-4)/N;x,y=k%W*S,k//W*S;sheet.paste(ims[i].resize((S-4,S-4)),(x+2,y+2))
        d.rectangle([x+2+le*q,y+2+t*q,x+1+r*q,y+1+b*q],outline='lime')
    f=io.BytesIO();sheet.save(f,'JPEG',quality=70);e=base64.b64encode(f.getvalue()).decode()
    print('SHOT-BEGIN',name)
    for k in range(0,len(e),2000): print(e[k:k+2000])
    print('SHOT-END')
for k,l in groups.items():
    print('GROUP',k,len(l),l[:3])
rest=[]
for k,l in groups.items():
    if k in('none','nocut'): random.shuffle(l); show(k,l[:72])
    elif k=='white': l.sort(key=lambda z:(z[1][1]-z[1][0])*(z[1][3]-z[1][2])); show(k,l[:60]+random.sample(l[60:],24))
    else: rest+=l[:96]
show('others',rest[:180])
