import collections,re,time,io,UnityPy
from game import Game
t=time.time();g=Game();print('VERSION',g.version,len(g.files),'files',len(g.ekey),'keys',len(g.cc['archives'].split()),'archives',round(time.time()-t),'s')
win=g.pick('Windows','enUS','Production')
aud=[f for f in win if re.search(r'-audio-\d+\.unity3d$',f[0])]
fam=collections.defaultdict(lambda:[0,0])
for f in aud:
    k=re.sub(r'(-[0-9a-f]{8})?-audio-\d+\.unity3d$','',f[0].split('/')[-1]);fam[k][0]+=1;fam[k][1]+=f[2]
for k,(n,b) in sorted(fam.items(),key=lambda x:-x[1][1]): print(f'FAM {b/1e6:8.1f} MB {n:4d} {k}')
ggm=[f for f in win if re.search(r'(globalgamemanagers|level0)$',f[0])];print('GGM',[(f[0],f[2]) for f in ggm])
g.index([g.ekey[f[1]] for f in ggm])
ver=re.search(rb'\d{4}\.\d+\.\d+[abfp]\d+',g.read(min(ggm,key=lambda f:f[2]))).group().decode();print('UNITY',ver)
import UnityPy.config;UnityPy.config.FALLBACK_UNITY_VERSION=ver
one=[f for f in aud if 'soundotherminion_base_enus' in f[0]];one=[min(one,key=lambda f:abs(f[2]-3e6))]
one+=[min([f for f in aud if 'soundspell_base_global' in f[0]],key=lambda f:abs(f[2]-3e6))]
t=time.time();miss=g.index([g.ekey[f[1]] for f in one]);print('NOT IN ARCHIVES',len(miss),round(time.time()-t),'s')
for f in one:
    d=g.read(f);print('GOT',f[0],len(d),d[:32])
    env=UnityPy.load(d);print('TYPES',collections.Counter(o.type.name for o in env.objects))
    n=0
    for o in env.objects:
        if o.type.name!='AudioClip': continue
        c=o.read();n+=1
        if n<=12: print('CLIP',c.m_Name,'len',round(c.m_Length,2),'hz',c.m_Frequency,'ch',c.m_Channels,'fmt',c.m_CompressionFormat,'bytes',c.m_Resource.m_Size)
        if n==1:
            try:
                for name,w in c.samples.items(): print('DECODED',name,len(w),w[:12])
            except Exception as e: print('DECODE FAILED',repr(e)[:300])
