"""Fetches single files of the current Hearthstone build from Blizzard's download server."""
import concurrent.futures as cf,hashlib,io,math,struct,threading,time,urllib.request,zlib
UA={'User-Agent':'Hearthsounds (+https://github.com/ih8legal/Hearthsounds)'}
def get(u,rng=None):
    h=dict(UA)
    if rng: h['Range']=f'bytes={rng[0]}-{rng[0]+rng[1]-1}'
    for t in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=90).read()
        except Exception as e:
            if t==3 or getattr(e,'code',0) in (403,404): raise
            time.sleep(2*(t+1))
def blte(d):
    assert d[:4]==b'BLTE',d[:8]
    hs,=struct.unpack('>i',d[4:8])
    def dec(b): return b[1:] if b[:1]==b'N' else zlib.decompress(b[1:])
    if not hs: return dec(d[8:])
    n=int.from_bytes(d[9:12],'big');o=12;p=hs;out=[]
    for i in range(n):
        e,_=struct.unpack('>ii',d[o:o+8]);o+=24;out.append(dec(d[p:p+e]));p+=e
    return b''.join(out)
class Game:
    def __init__(s,region='us',product='hsb'):
        b=f'http://{region}.patch.battle.net:1119/{product}'
        row=lambda t,k:[l.split('|') for l in get(b+t).decode().splitlines() if l.startswith(k+'|')][0]
        v=row('/versions',region);c=row('/cdns',region)
        s.version=v[5];s.path=c[1];s.hosts=c[2].split()
        cfg=lambda k:dict(l.split(' = ',1) for l in s.item('config',k).decode().splitlines() if ' = ' in l)
        s.bc=cfg(v[1]);s.cc=cfg(v[2])
        s._install();s._encoding()
    def item(s,kind,k,suffix='',rng=None):
        for i,h in enumerate(s.hosts):
            try: return get(f'http://{h}/{s.path}/{kind}/{k[:2]}/{k[2:4]}/{k}{suffix}',rng)
            except Exception:
                if i==len(s.hosts)-1: raise
    def _install(s):
        f=io.BytesIO(blte(s.item('data',s.bc['install'].split()[1])));f.read(2)
        _,hs,tc,ec=struct.unpack('>BBHI',f.read(8));d=f.read();p=0;s.tags={}
        def cstr():
            nonlocal p
            e=d.index(b'\0',p);r=d[p:e].decode();p=e+1;return r
        n=math.ceil(ec/8)
        for _ in range(tc): t=cstr();s.tags[t]=d[p+2:p+2+n];p+=2+n
        s.files=[]
        for i in range(ec):
            name=cstr();s.files.append((name,d[p:p+hs].hex(),struct.unpack('>I',d[p+hs:p+hs+4])[0],i));p+=hs+4
    def pick(s,*tags): return [f for f in s.files if all(s.tags[t][f[3]//8]>>(7-f[3]%8)&1 for t in tags)]
    def _encoding(s):
        d=blte(s.item('data',s.bc['encoding'].split()[1]))
        _,ch,eh,cps,eps,cpc,epc,_,sl=struct.unpack('>BBBHHIIBI',d[2:22]);o=22+sl+cpc*32;s.ekey={}
        for i in range(cpc):
            pg=d[o:o+cps*1024];o+=cps*1024;q=0
            while q+6+ch+eh<=len(pg) and pg[q]:
                n=pg[q];s.ekey[pg[q+6:q+6+ch].hex()]=pg[q+6+ch:q+6+ch+eh].hex();q+=6+ch+eh*n
    def index(s,want):
        """Finds the archives that hold these encoding keys."""
        s.where={};want=set(want);left=set(want);lock=threading.Lock()
        def one(a):
            if not left: return
            d=s.item('data',a,'.index')
            for b in range(0,len(d)-28,4096):
                for q in range(b,b+4096-23,24):
                    k=d[q:q+16].hex()
                    if k in left:
                        with lock: s.where[k]=(a,)+struct.unpack('>II',d[q+16:q+24])[::-1];left.discard(k)
        with cf.ThreadPoolExecutor(16) as ex: list(ex.map(one,reversed(s.cc['archives'].split())))
        return left
    def read(s,f):
        e=s.ekey[f[1]]
        if e in getattr(s,'where',{}):
            a,off,size=s.where[e];raw=s.item('data',a,rng=(off,size))
        else: raw=s.item('data',e)
        d=blte(raw);assert hashlib.md5(d).hexdigest()==f[1],'checksum '+f[0];return d
