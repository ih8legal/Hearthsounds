import collections,concurrent.futures as cf,json,re,time,UnityPy,UnityPy.config
from game import Game
def clips(a):
    name,d,ver=a;UnityPy.config.FALLBACK_UNITY_VERSION=ver;out=[]
    for o in UnityPy.load(d).objects:
        if o.type.name=='AudioClip':
            c=o.read();out.append((c.m_Name,name,round(c.m_Length,2),c.m_Channels,c.m_Resource.m_Size))
    return out
if __name__=='__main__':
    t=time.time();g=Game();win=g.pick('Windows','enUS','Production')
    aud=[f for f in win if re.search(r'-audio-\d+\.unity3d$',f[0])]
    print('FETCH',len(aud),'files',round(sum(f[2] for f in aud)/1e9,2),'GB')
    ggm=[f for f in win if f[0].endswith('level0')][0]
    left=g.index([g.ekey[f[1]] for f in aud+[ggm]]);print('LOOSE FILES',len(left),'IN ARCHIVES',len(g.where),round(time.time()-t),'s')
    ver=re.search(rb'\d{4}\.\d+\.\d+[abfp]\d+',g.read(ggm)).group().decode()
    allc=[]
    with cf.ThreadPoolExecutor(8) as net,cf.ProcessPoolExecutor(4) as cpu:
        for i in range(0,len(aud),32):
            part=aud[i:i+32];data=list(net.map(g.read,part))
            for r in cpu.map(clips,[(re.sub(r'(-[0-9a-f]{8})?-audio-\d+\.unity3d$','',f[0].split('/')[-1]),d,ver) for f,d in zip(part,data)]): allc+=r
    print('DONE',len(allc),'clips',round(sum(c[4] for c in allc)/1e9,2),'GB packed',round(time.time()-t),'s')
    by={}
    for c in allc: by.setdefault(c[0].lower(),c)
    print('DIFFERENT NAMES',len(by))
    json.dump(sorted(by.values()),open('clips.json','w'),separators=(',',':'))
    ix=json.load(open('index.json'));cards=[c for c in ix['cards'] if not c.get('copy')]
    want={f for c in ix['cards'] for s in c.get('sounds',[]) for f in s['f']}
    hit={f for f in want if f.lower() in by};size=sum(by[f.lower()][4] for f in hit)
    print('LINKED SOUND FILES',len(want),'IN GAME',len(hit),'SIZE MB',round(size/1e6))
    print('  not in game e.g.',sorted(want-hit)[:25])
    print('  where',collections.Counter(by[f.lower()][1] for f in hit).most_common(12))
    ids={c['id'].lower():c for c in ix['cards']}
    per=collections.defaultdict(list)
    for k,c in by.items():
        for m in re.finditer(r'(?=(?:^|_)([a-z0-9]+(?:_[a-z0-9]+){1,2}?)(?=_|$))',k):
            if m.group(1) in ids: per[m.group(1)].append(c[0]);break
    none=[c for c in cards if not c.get('sounds')];got=[c for c in none if c['id'].lower() in per]
    print('CARDS',len(cards),'WITHOUT SOUNDS',len(none),'GAME HAS SOME FOR',len(got),collections.Counter(c['set'] for c in got).most_common(8))
    print('  of',collections.Counter((c['type']) for c in none),'found',collections.Counter(c['type'] for c in got))
    be=[c for c in cards if c['set']=='BE'];print('BE',len(be),'now',sum(bool(c.get('sounds')) for c in be),'with game',sum(bool(c.get('sounds')) or c['id'].lower() in per for c in be),collections.Counter(c['type'] for c in be if not c.get('sounds') and c['id'].lower() not in per))
    for c in be[:14]: print('  ',c['id'],c['name'],'|',c['type'],'|',per.get(c['id'].lower()))
    extra=size+sum(by[n.lower()][4] for c in got for n in per[c['id'].lower()] if n not in hit);print('TOTAL TO HOST MB',round(extra/1e6))
