"""Counts the formats of every sound that cards use."""
import collections,json,struct,sys
sys.path.insert(0,'app-repo/tools')
import game_sounds as g, sound_places as s
from game_files import Game
import concurrent.futures
def job(j):
    file,stored,places=j;out=collections.Counter();odd=[]
    first=s.pieces_start(stored)
    for name,place in places:
        a,n=s.span(place);d=s.take(stored[first+a:first+a+n],place)
        v,c,h,nm,size,kind=struct.unpack('<6I',d[4:28]);at=60 if v else 64
        u=int.from_bytes(d[at:at+8],'little');more=u&1;at+=8;x=[]
        while more:
            w=int.from_bytes(d[at:at+4],'little');more,l,t=w&1,w>>1&0xFFFFFF,w>>25;x.append((t,l if t!=11 else 0));at+=4+l
        k=(v,kind,u>>1&15,u>>5&3,tuple(x));out[k]+=1;fr=u>>34
        if fr==0 or k[2]!=8 or k[3]>1 or kind!=15: odd.append((name,k,fr))
    return out,odd
if __name__=='__main__':
    ix=json.load(open('app-repo/app/src/main/assets/index.json'));G=ix['game']
    by=collections.defaultdict(list)
    for line in G['sounds'].splitlines():
        n,p=line.split('\t');f,*r=map(int,p.split());by[f].append((n,r))
    game=Game().open('Windows','enUS','Production');files={}
    for f in game.files:
        if g.wanted(f[0]): files[game.where(f)[0],game.where(f)[1]]=f
    look={}
    for (k,st),f in files.items(): look.setdefault(k,[]).append((st,f))
    jobs=[]
    for i,p in by.items():
        k,st=G['files'][i]['key'],G['files'][i]['start'];jobs.append((max((x for x in look[k] if x[0]<=st),key=lambda x:x[0])[1],p))
    tot=collections.Counter();odd=[]
    with concurrent.futures.ThreadPoolExecutor(8) as net,concurrent.futures.ProcessPoolExecutor() as cpu:
        for i in range(0,len(jobs),16):
            part=jobs[i:i+16];data=list(net.map(lambda j:game.download(j[0]),part))
            for c,o in cpu.map(job,[(j[0],d,j[1]) for j,d in zip(part,data)]): tot+=c;odd+=o
    print('TOTAL',sum(tot.values()))
    for k,n in tot.most_common(40): print('FORMAT version %d kind %d rate %d channels %d extras %s'%k,n)
    print('ODD',len(odd),odd[:40])
