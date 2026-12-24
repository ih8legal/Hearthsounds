"""How little has to be downloaded to get one single sound from Blizzard's server?

Reads a small sample of bundles in full to learn their layout, then fetches a few sounds again
with one small request each and compares the bytes.
"""
import bisect,collections,random,statistics,struct,sys,time,urllib.request,warnings,zlib
sys.path.insert(0,'app-repo/tools')
import game_files,game_sounds,lz4.block,UnityPy,UnityPy.config
warnings.simplefilter('ignore')
KB=1024

g=game_files.Game();g.open('Windows','enUS','Production')
level=next(f for f in g.files if f[0].endswith('/level0'))
UnityPy.config.FALLBACK_UNITY_VERSION=game_sounds.UNITY_VERSION.search(g.read(level)).group().decode()
wanted=[f for f in g.files if game_sounds.wanted(f[0])]
sizes=sorted(f[2] for f in wanted)
print('BUNDLES',len(wanted),'total GB',round(sum(sizes)/1e9,2),'median MB',round(statistics.median(sizes)/1e6,2),'mean MB',round(statistics.mean(sizes)/1e6,2),'max MB',round(sizes[-1]/1e6,1))

def place(f):
    key=g._stored[f[1]]
    if key in g._places:
        a,start,size=g._places[key];return a,start,size
    return key,0,None
def raw(f):
    key,start,size=place(f)
    return g._item('data',key,'',start if size else None,size)

def outer(d):
    """Blocks of the download container: (start in download, size there, start in file, size in file, kind)."""
    h=int.from_bytes(d[4:8],'big');out=[];u=0
    if not h: return [(8,len(d)-8,0,None,d[8:9])]
    n=int.from_bytes(d[9:12],'big');at=h
    for i in range(n):
        c,s=struct.unpack('>II',d[12+24*i:20+24*i]);out.append((at,c,u,s,d[at:at+1]));at+=c;u+=s
    return out
def unlz(kind,b,n):
    return b if kind==0 else lz4.block.decompress(b,uncompressed_size=n) if kind in(2,3) else None
def inner(d):
    """Layout of a Unity bundle: blocks (start in file, size there, start in contents, size, kind) and files."""
    p=d.index(b'\0')+1;ver,=struct.unpack('>I',d[p:p+4]);p+=4
    p=d.index(b'\0',p)+1;p=d.index(b'\0',p)+1
    size,c,u,flags=struct.unpack('>qIII',d[p:p+20]);p+=20
    if ver>=7: p=(p+15)&~15
    if flags&0x80: info=d[len(d)-c:];data=p
    else: info=d[p:p+c];data=p+c
    if flags&0x200: data=(data+15)&~15
    info=unlz(flags&63,info,u);q=16
    n,=struct.unpack('>I',info[q:q+4]);q+=4;bl=[];at=data;o=0
    for _ in range(n):
        us,cs,fl=struct.unpack('>IIH',info[q:q+10]);q+=10;bl.append((at,cs,o,us,fl&63));at+=cs;o+=us
    n,=struct.unpack('>I',info[q:q+4]);q+=4;files={}
    for _ in range(n):
        off,sz,_f=struct.unpack('>qqI',info[q:q+20]);q+=20;e=info.index(b'\0',q);files[info[q:e].decode()]=(off,sz);q=e+1
    return bl,files
def over(bl,a,b):
    return [x for x in bl if x[2]<b and x[2]+x[3]>a]
def plan(ob,ib,a,b):
    """The one byte range of the download that holds contents[a:b], and how to unpack it."""
    ins=over(ib,a,b)
    if all(x[4]==0 for x in ins): fa=ins[0][0]+a-ins[0][2];fb=ins[-1][0]+b-ins[-1][2]
    else: fa=ins[0][0];fb=ins[-1][0]+ins[-1][1]
    outs=over(ob,fa,fb)
    if all(x[4]==b'N' for x in outs): da=outs[0][0]+1+fa-outs[0][2];db=outs[-1][0]+1+fb-outs[-1][2]
    else: da=outs[0][0];db=outs[-1][0]+outs[-1][1]
    return da,db,(ins,outs,fa,fb,a,b)
def carry_out(part,da,how):
    ins,outs,fa,fb,a,b=how
    if all(x[4]==b'N' for x in outs) and len(outs)==1: f=part
    else:
        f=b''
        for at,c,u,s,k in outs:
            piece=part[max(0,at-da):at+c-da]
            if k==b'N':
                skip=1 if at>=da else 0;f+=piece[skip:]
            else: f+=zlib.decompress(piece[1:])
        if not all(x[4]==b'N' for x in outs): f=f[fa-outs[0][2]:fb-outs[0][2]]
    if all(x[4]==0 for x in ins): return f
    out=b''.join(unlz(k,f[at-fa:at-fa+c],s) for at,c,o,s,k in ins)
    return out[a-ins[0][2]:b-ins[0][2]]
def fsb(d):
    ver,n,hs,ns,ds,mode=struct.unpack('<6I',d[4:28]);p=60 if ver==1 else 64
    more=struct.unpack('<Q',d[p:p+8])[0]&1;p+=8;crc=None
    while more:
        h,=struct.unpack('<I',d[p:p+4]);more=h&1;p+=4
        if h>>25==11: crc,=struct.unpack('<I',d[p:p+4])
        p+=h>>1&0xFFFFFF
    return mode,crc

random.seed(7);sample=random.sample(wanted,12)
need=[];clip=[];kinds=collections.Counter();okinds=collections.Counter();modes=collections.Counter();crcs=collections.Counter();tests=[]
for f in sample:
    r=raw(f);d=game_files.unpack(r);ob=outer(r);ib,files=inner(d)
    for x in ob: okinds[x[4].decode()]+=1
    for x in ib: kinds[x[4]]+=1
    print('BUNDLE',f[0].split('/')[-1],'MB',round(len(r)/1e6,2),'->',round(len(d)/1e6,2),'outer blocks',len(ob),'inner blocks',len(ib),'KB each',round(statistics.mean(x[3] for x in ib)/KB))
    n=0
    for o in UnityPy.load(d).objects:
        if o.type.name!='AudioClip': continue
        c=o.read();src=c.m_Resource.m_Source.split('/')[-1]
        if src not in files or not c.m_Resource.m_Size: continue
        a=files[src][0]+c.m_Resource.m_Offset;b=a+c.m_Resource.m_Size
        da,db,how=plan(ob,ib,a,b);need.append(db-da);clip.append(b-a);n+=1
        if n<=40:
            whole=carry_out(r[da:db],da,how);assert whole[:4]==b'FSB5',(c.m_Name,whole[:8]);m,crc=fsb(whole);modes[m]+=1;crcs[crc]+=1
        if n==5: tests.append((f,c.m_Name,da,db,how,whole,round(c.m_Length,1)))
q=lambda l,p:sorted(l)[int(p*(len(l)-1))]
print('SOUNDS',len(need),'own size KB median',round(q(clip,.5)/KB),'90%',round(q(clip,.9)/KB))
print('TO DOWNLOAD FOR ONE KB median',round(q(need,.5)/KB),'90%',round(q(need,.9)/KB),'max',round(max(need)/KB))
print('OUTER KINDS',dict(okinds),'INNER KINDS',dict(kinds),'(0 plain, 2/3 LZ4)','SOUND FORMATS',dict(modes),'(15 = Vorbis)','DIFFERENT SETUP HEADERS',len(crcs),crcs.most_common(12))
for f,name,da,db,how,whole,secs in tests[:8]:
    key,start,size=place(f);t=time.time();part=g._item('data',key,'',start+da,db-da);ms=round((time.time()-t)*1000)
    print('ONE SOUND',name,secs,'s | asked for',round((db-da)/KB,1),'KB of',round(f[2]/1e6,1),'MB |','in archive' if size else 'own file','|',ms,'ms | same bytes',carry_out(part,da,how)==whole)
key,start,size=place(sample[0])
servers=[l.split('|') for l in game_files.fetch(game_files.PATCH_SERVER+'/cdns').decode().splitlines() if l.startswith('us|')][0]
print('SERVERS',servers[3])
for h in sorted({s.split('/')[2] for s in servers[3].split()}|set(g._hosts)):
    try:
        with urllib.request.urlopen(urllib.request.Request(f'https://{h}/{g._path}/data/{key[:2]}/{key[2:4]}/{key}',headers={'User-Agent':game_files.UA,'Range':f'bytes={start}-{start+3}'}),timeout=20) as x: print('HTTPS',h,x.status,x.read(),x.headers.get('Cache-Control'))
    except Exception as e: print('HTTPS',h,repr(e)[:120])
