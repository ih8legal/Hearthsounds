"""Reads every card's sound references, all the way to the clips, and writes them down for a closer look."""
import collections,concurrent.futures,gzip,json,re,sys,time,warnings
sys.path.insert(0,'app-repo/tools')
from game_files import Game,check,unpack
import UnityPy,UnityPy.config
warnings.simplefilter('ignore')
GUID=re.compile(r':([0-9a-f]{32})$')
def guid(ref):
    m=GUID.search(ref or '');return m and m.group(1)
def load(job):
    file,stored,unity=job;UnityPy.config.FALLBACK_UNITY_VERSION=unity
    return UnityPy.load(check(file,unpack(stored)))
def container(env):
    for o in env.objects:
        if o.type.name=='AssetBundle': return o.assets_file.objects,{k:v['asset']['m_PathID'] for k,v in o.read_typetree()['m_Container']}
def parts(objects,go):
    return [objects[c['component']['m_PathID']] for c in objects[go].read_typetree()['m_Component'] if c['component']['m_PathID'] in objects]
def refs_in(x,path=''):
    if isinstance(x,dict):
        for k,v in x.items(): yield from refs_in(v,path+'.'+k if path else k)
    elif isinstance(x,list):
        for i,v in enumerate(x): yield from refs_in(v,f'{path}[{i}]')
    elif isinstance(x,str) and '.prefab:' in x: yield path,x
def defs(job):
    """Card definitions in one file: {guid: {...}}"""
    objects,inside=container(load(job[0]));out={}
    for g in job[1]:
        p=inside.get(g)
        if not p or p not in objects: out[g]=None;continue
        for o in parts(objects,p):
            if o.type.name=='MonoBehaviour':
                t=o.read_typetree()
                if 'm_PlayEffectDef' in t:
                    leg=t.get('m_LegendaryHeroSkinConfig') or {}
                    out[g]={'refs':[(a,b) for a,b in refs_in(t)],'emotes':[(e['m_emoteType'],e['m_emoteSoundSpellPath'],e['m_emoteGameStringKey']) for e in t.get('m_EmoteDefs',[])],'legend':leg.get('m_PathID',0)}
                    if leg.get('m_PathID') and leg.get('m_FileID')==0 and leg['m_PathID'] in objects: out[g]['legendtree']=[(a,b) for a,b in refs_in(objects[leg['m_PathID']].read_typetree())]
    return out
def sounds(job):
    """Prefabs in one file: {guid: [name, fields of its own script, [[clip, [random clips], delay]]]}"""
    objects,inside=container(load(job[0]));out={}
    for g in job[1]:
        p=inside.get(g)
        if not p or p not in objects: out[g]=None;continue
        found=[];script=[];extra=None;name=objects[p].read_typetree()['m_Name'];todo=[(p,0)]
        while todo:
            go,depth=todo.pop(0)
            if go not in objects: continue
            for o in parts(objects,go):
                if o.type.name=='MonoBehaviour':
                    t=o.read_typetree()
                    if 'm_AudioClip' in t and 'm_RandomClips' in t: found.append([t['m_AudioClip'],[r.get('m_Clip') if isinstance(r,dict) else r for r in t['m_RandomClips']],o.path_id,t['m_Category']])
                    elif depth==0:
                        try: cls=o.read(check_read=False).m_Script.read().m_ClassName
                        except Exception: cls='?'
                        script.append(cls)
                        for k in t:
                            if k.startswith('m_CardSpecific') or k in('m_MusicStingerData',): extra=(k,t[k])
                elif o.type.name in('Transform','RectTransform'):
                    for ch in o.read_typetree()['m_Children']:
                        c=objects.get(ch['m_PathID'])
                        if c: todo.append((c.read_typetree()['m_GameObject']['m_PathID'],depth+1))
        out[g]=[name,script,found,extra]
    return out
def run(g,by,unity,where,guids,work,label):
    todo=collections.defaultdict(list);lost=collections.Counter()
    for x in guids:
        n=where.get(x)
        if n in by: todo[n].append(x)
        else: lost[n]+=1
    names=sorted(todo,key=lambda n:-by[n][2]);print(label,'GUIDS',len(guids),'FILES',len(names),round(sum(by[n][2] for n in names)/1e6),'MB','NOT HERE',lost.most_common(6),flush=True)
    out={};t=time.time()
    with concurrent.futures.ThreadPoolExecutor(8) as net,concurrent.futures.ProcessPoolExecutor() as cpu:
        for i in range(0,len(names),16):
            part=names[i:i+16];jobs=[((by[n],d,unity),todo[n]) for n,d in zip(part,net.map(lambda n:g.download(by[n]),part))]
            for r in cpu.map(work,jobs): out.update(r)
    print(label,'DONE',len(out),'EMPTY',sum(v is None for v in out.values()),round(time.time()-t,1),'s',flush=True);return out
if __name__=='__main__':
    g=Game().open('Windows','enUS','Production');by={f[0].replace('\\','/').split('/')[-1]:f for f in g.files}
    level=next(f for f in g.files if f[0].endswith('/level0'));unity=re.search(rb'\d{4}\.\d+\.\d+[abfp]\d+',g.read(level)).group().decode();UnityPy.config.FALLBACK_UNITY_VERSION=unity
    t=time.time();cards={};where={}
    for o in UnityPy.load(g.read(by['asset_manifest.unity3d'])).objects:
        if o.type.name=='MonoBehaviour':
            x=o.read_typetree()
            if x['m_Name']=='cards_map': cards={k:guid(v) for k,v in zip(x['map']['keys'],x['map']['values'])}
            if x['m_Name']=='base_assets_catalog': where={a['guid']:x['m_bundleNames'][a['bundleId']] for a in x['m_assets']}
    print('MANIFEST',len(cards),'cards',len(where),'assets',round(time.time()-t,1),'s')
    d=run(g,by,unity,where,sorted(set(cards.values())),defs,'DEFS')
    kinds=collections.Counter();want=set()
    for v in d.values():
        for a,b in (v or {}).get('refs',[]):
            k=re.sub(r'\[\d+\]','',a);kinds[k]+=1
            if 'SoundSpellPath' in k or 'SoundSpell' in k or k=='m_AnnouncerLinePath': want.add(guid(b))
    print('REF FIELDS',json.dumps(kinds.most_common()))
    s=run(g,by,unity,where,sorted(x for x in want if x),sounds,'SOUNDS')
    clips={c for v in s.values() if v for f in v[2] for c in [f[0],*f[1]] if c}
    print('CLASSES',collections.Counter(c for v in s.values() if v for c in v[1]).most_common(30));print('CLIPS',len(clips))
    out={'version':g.version,'cards':cards,'defs':d,'sounds':s,'clips':{c:where.get(guid(c)) for c in clips},'have':sorted(n for n in by if 'audio' in n or n.endswith('content-0.unity3d'))}
    open('raw-links.json.gz','wb').write(gzip.compress(json.dumps(out,separators=(',',':')).encode(),9));print('SIZE',len(open('raw-links.json.gz','rb').read()))
