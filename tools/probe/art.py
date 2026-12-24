import json,random,io,base64,sys,concurrent.futures as cf,urllib.request
from PIL import Image,ImageDraw
import numpy as np
cards=[c for c in json.load(open('index.json'))['cards'] if not c.get('copy')]
random.seed(5)
by={}
for c in cards: by.setdefault(c['set'],[]).append(c['id'])
ids=[]
for s,l in by.items(): ids+=random.sample(l,min(len(l),60 if s=='LEGACY' else 16))
def get(i):
    try:
        r=urllib.request.Request(f'https://art.hearthstonejson.com/v1/256x/{i}.webp',headers={'User-Agent':'Hearthsounds build (+https://github.com/ih8legal/Hearthsounds)'})
        return i,Image.open(io.BytesIO(urllib.request.urlopen(r,timeout=30).read())).convert('RGB')
    except Exception as e: return i,None
with cf.ThreadPoolExecutor(6) as ex: ims=dict(ex.map(get,ids))
print('TOTAL',len(ids),'MISSING',[i for i,m in ims.items() if m is None])
TOL=14
def side(a):  # a: lines x samples x 3, line 0 is the edge
    c=np.median(a[0].astype(int),axis=0)
    def frac(k): return float((np.abs(a[k].astype(int)-c).max(axis=1)<=TOL).mean())
    f=[frac(k) for k in range(int(len(a)*.4))]
    return c,f
def analyse(im):
    a=np.asarray(im);out=[]
    for v in (a,a[::-1],a.transpose(1,0,2),a.transpose(1,0,2)[:,::-1] if 0 else a[:,::-1].transpose(1,0,2)):
        c,f=side(v);n=0
        if f[0]>=.55:
            while n<len(f) and f[n]>=.06: n+=1
        out.append((n,f[0],tuple(int(x) for x in c)))
    return out   # top bottom left right
light,dark,colour=[],[],[]
for i,m in ims.items():
    if m is None: continue
    r=analyse(m)
    if any(n>1 for n,_,_ in r):
        cs=[c for n,_,c in r if n>1]
        c=cs[0]
        k=light if min(c)>=140 and max(c)-min(c)<=16 else dark if max(c)<=40 else colour
        k.append((i,r))
for n,l in (('light',light),('dark',dark),('colour',colour)):
    print('GROUP',n,len(l))
    for i,r in l: print('  ',i,[(a,round(b,2),c) for a,b,c in r])
    l=l[:96]
    if not l: continue
    W=12;H=(len(l)+W-1)//W;S=130
    sheet=Image.new('RGB',(W*S,H*S),'magenta');d=ImageDraw.Draw(sheet)
    for k,(i,r) in enumerate(l):
        m=ims[i].resize((S-4,S-4));x,y=k%W*S,k//W*S;sheet.paste(m,(x+2,y+2))
        q=(S-4)/256;t,b,le,ri=[z[0]*q for z in r]
        d.rectangle([x+2+le,y+2+t,x+S-3-ri,y+S-3-b],outline='lime')
    f=io.BytesIO();sheet.save(f,'JPEG',quality=70);e=base64.b64encode(f.getvalue()).decode()
    print('SHOT-BEGIN',n)
    for k in range(0,len(e),2000): print(e[k:k+2000])
    print('SHOT-END')
