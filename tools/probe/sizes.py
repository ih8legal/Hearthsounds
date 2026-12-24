"""Reads the file list of the current Hearthstone build. Downloads no game files."""
import collections,io,math,re,shutil,struct,urllib.request,zlib
UA={'User-Agent':'Hearthsounds size check (+https://github.com/ih8legal/Hearthsounds)'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60).read()
def blte(d):
    hs,=struct.unpack('>i',d[4:8])
    def dec(b): return b[1:] if b[:1]==b'N' else zlib.decompress(b[1:])
    if not hs: return dec(d[8:])
    n=int.from_bytes(d[9:12],'big');o=12;p=hs;out=[]
    for i in range(n):
        e,_=struct.unpack('>ii',d[o:o+8]);o+=24;out.append(dec(d[p:p+e]));p+=e
    return b''.join(out)
base='http://us.patch.battle.net:1119/hsb'
v=get(base+'/versions').decode();print(v)
c=get(base+'/cdns').decode();print(c)
row=[l.split('|') for l in v.splitlines() if l.startswith('us|')][0]
cd=[l.split('|') for l in c.splitlines() if l.startswith('us|')][0]
path=cd[1]
def item(kind,k):
    err=None
    for h in cd[2].split()+['level3.blizzard.com']:
        try: return get(f'http://{h}/{path}/{kind}/{k[:2]}/{k[2:4]}/{k}')
        except Exception as e: err=e;print('  ',h,e)
    raise err
bc=dict(l.split(' = ',1) for l in item('config',row[1]).decode().splitlines() if ' = ' in l)
print({k:x for k,x in bc.items() if k.startswith(('build','install','encoding','root'))})
inst=blte(item('data',bc['install'].split()[1]))
f=io.BytesIO(inst);assert f.read(2)==b'IN'
_,hs,tc,ec=struct.unpack('>BBHI',f.read(8))
def cstr():
    b=bytearray()
    while (x:=f.read(1))!=b'\0': b+=x
    return b.decode()
tags={}
for _ in range(tc):
    n=cstr();t,=struct.unpack('>H',f.read(2));tags[n]=(t,f.read(math.ceil(ec/8)))
ents=[]
for _ in range(ec):
    n=cstr();h=f.read(hs).hex();s,=struct.unpack('>I',f.read(4));ents.append((n,h,s))
print('TAGS',{n:t for n,(t,_) in tags.items()})
has=lambda t,i:tags[t][1][i//8]>>(7-i%8)&1
print('ENTRIES',ec)
for plat in [t for t in ('Windows','OSX','Android','iOS') if t in tags]:
    sel=[e for i,e in enumerate(ents) if has(plat,i) and ('enUS' not in tags or has('enUS',i)) and ('Production' not in tags or has('Production',i))]
    print('PLATFORM',plat,len(sel),'files',round(sum(e[2] for e in sel)/1e9,2),'GB')
    if plat!='Windows': continue
    g=collections.defaultdict(lambda:[0,0,''])
    for n,_,s in sel:
        b=re.split(r'[\\/]',n)[-1].lower();k=re.sub(r'[0-9a-f]{16,}','#',b);k=re.sub(r'\d+','N',k)
        g[k][0]+=1;g[k][1]+=s;g[k][2]=n
    for k,(a,b,n) in sorted(g.items(),key=lambda x:-x[1][1])[:50]: print(f'   {b/1e6:9.1f} MB {a:5d} {k}   e.g. {n}')
    snd=[e for e in sel if re.search('sound|audio|_vo|voice',e[0],re.I)]
    print('SOUNDLIKE',plat,len(snd),round(sum(e[2] for e in snd)/1e9,2),'GB')
    for n,_,s in snd[:40]: print('     ',n,round(s/1e6,1))
d=shutil.disk_usage('.');print('DISK free',round(d.free/1e9,1),'of',round(d.total/1e9,1),'GB')
