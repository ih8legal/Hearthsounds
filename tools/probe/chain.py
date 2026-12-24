"""Follows the chain from a card to its audio clips for a few cards."""
import json,re,sys,warnings,collections,time
sys.path.insert(0,'app-repo/tools')
from game_files import Game
import UnityPy,UnityPy.config
warnings.simplefilter('ignore')
g=Game().open('Windows','enUS','Production')
by={f[0].replace('\\','/').split('/')[-1]:f for f in g.files}
level=next(f for f in g.files if f[0].endswith('/level0'))
UnityPy.config.FALLBACK_UNITY_VERSION=re.search(rb'\d{4}\.\d+\.\d+[abfp]\d+',g.read(level)).group().decode()
def short(x,n=1500):
    s=json.dumps(x,default=lambda b:repr(b)[:60],ensure_ascii=False);return s[:n]+(' …%d'%len(s) if len(s)>n else '')
t0=time.time();env=UnityPy.load(g.read(by['asset_manifest.unity3d']));cat={};cards={}
for o in env.objects:
    if o.type.name=='MonoBehaviour':
        t=o.read_typetree();n=t['m_Name']
        print('MANIFEST',n,{k:(len(v) if hasattr(v,'__len__') else v) for k,v in t.items()})
        if n=='base_assets_catalog': cat=t
        if n=='cards_map': cards=dict(zip(t['map']['keys'],t['map']['values']))
    if o.type.name=='TextAsset': print('TEXT',o.read().m_Name,len(o.read().m_Script),repr(o.read().m_Script[:300]))
print('READ manifest',round(time.time()-t0,1),'s');bn=next((k for k,v in cat.items() if isinstance(v,list) and v and isinstance(v[0],str)),None);print('NAMES FIELD',bn,short(cat[bn][:5]) if bn else list(cat))
where={a['guid']:a['bundleId'] for a in cat['m_assets']};names=cat[bn]
print('ASSETS',len(where),'BUNDLES',len(names),'CARDS',len(cards),short(list(cards.items())[:3]))
envs={}
def bundle(guid):
    i=where.get(guid)
    if i is None: return None,None
    n=names[i]
    if n not in envs:
        if n not in by: return n,None
        envs[n]=UnityPy.load(g.read(by[n]))
    return n,envs[n]
def asset(guid):
    n,e=bundle(guid)
    if e is None: return n,None
    for o in e.objects:
        if o.type.name=='AssetBundle':
            for k,v in o.read_typetree()['m_Container']:
                if k==guid: return n,(o.assets_file.objects[v['asset']['m_PathID']])
    return n,None
def comps(go):
    t=go.read_typetree();out=[]
    for c in t['m_Component']:
        p=c['component']['m_PathID'];o=go.assets_file.objects.get(p)
        if o: out.append(o)
    return t,out
def cls(o):
    try: return o.read(check_read=False).m_Script.read().m_ClassName
    except Exception as e: return '?'
def guid(p): return p.split(':')[-1] if p else None
def tree(go,depth=0,limit=3):
    t,cs=comps(go);print('  '*depth+'GO',t['m_Name'],[c.type.name if c.type.name!='MonoBehaviour' else cls(c) for c in cs])
    for c in cs:
        if c.type.name=='MonoBehaviour': print('  '*depth+'  MONO',cls(c),short({k:v for k,v in c.read_typetree().items() if k not in('m_GameObject','m_Enabled','m_Script','m_Name')},2600 if depth==0 else 900))
        if c.type.name=='AudioSource':
            a=c.read_typetree();print('  '*depth+'  AUDIO',short({k:a.get(k) for k in('m_audioClip','m_Volume','m_Pitch','Loop','m_PlayOnAwake')},300))
    if depth<limit:
        for c in cs:
            if c.type.name=='Transform':
                for ch in c.read_typetree()['m_Children']:
                    x=go.assets_file.objects.get(ch['m_PathID'])
                    if x: tree(go.assets_file.objects[x.read_typetree()['m_GameObject']['m_PathID']],depth+1,limit)
first=True
for card in ['EX1_298','CS2_029','HERO_08','ICC_833','EX1_016','CS2_106','REV_290','BE_171']:
    print('=== CARD',card,cards.get(card));n,go=asset(guid(cards.get(card)))
    if go is None: print('NO DEF',n);continue
    for c in comps(go)[1]:
        if c.type.name!='MonoBehaviour': continue
        t=c.read_typetree()
        if first: print('FIELDS',cls(c),list(t));first=False
        fx={k:v for k,v in t.items() if ('Effect' in k or 'Spell' in k or 'Announcer' in k or 'Emote' in k or 'Sound' in k or 'Audio' in k or 'Legend' in k) and v and v not in('',0,[]) and v!={'m_SpellPath':'','m_SoundSpellPaths':[]}}
        print('DEF',n,short(fx,3500))
        paths=re.findall(r'"([^"]+?\.prefab:[0-9a-f]{32})"',json.dumps(fx));shown=0
        for p in dict.fromkeys(paths):
            if shown>=(4 if card!='HERO_08' else 2): break
            b,x=asset(guid(p));print('--- SPELL',p,'in',b);shown+=1
            if x: tree(x)
