"""Looks inside a few card definitions and the asset manifest."""
import json,re,sys,warnings,collections
sys.path.insert(0,'app-repo/tools')
from game_files import Game
import UnityPy,UnityPy.config
warnings.simplefilter('ignore')
g=Game().open('Windows','enUS','Production')
by={f[0].replace('\\','/').split('/')[-1]:f for f in g.files}
level=next(f for f in g.files if f[0].endswith('/level0'))
unity=re.search(rb'\d{4}\.\d+\.\d+[abfp]\d+',g.read(level)).group().decode();UnityPy.config.FALLBACK_UNITY_VERSION=unity;print('UNITY',unity)
def short(x,n=1500):
    s=json.dumps(x,default=lambda b:repr(b)[:60],ensure_ascii=False);return s[:n]+(' …%d'%len(s) if len(s)>n else '')
def show(name,limit=6,want=None):
    env=UnityPy.load(g.read(by[name]));c=collections.Counter(o.type.name for o in env.objects);print('FILE',name,dict(c))
    n=0
    for o in env.objects:
        if o.type.name=='AssetBundle':
            t=o.read_typetree();print('CONTAINER',name,len(t['m_Container']),short(t['m_Container'][:4],700));print('DEPS',t.get('m_AssetBundleName'),short(t.get('m_Dependencies'),600));continue
        if o.type.name=='MonoBehaviour' and n<limit:
            try: t=o.read_typetree()
            except Exception as e: print('NO TREE',repr(e)[:200]);n+=1;continue
            script=None
            try: script=o.read(check_read=False).m_Script.read().m_ClassName
            except Exception as e: script='script? '+repr(e)[:80]
            if want and not want(t): continue
            n+=1;print('MONO',o.path_id,script,short(t,3500))
show('asset_manifest.unity3d',limit=8)
names=[n for n in by if n.startswith('carddef_base_global')]
print('CARDDEF FILES',len(names),sum(by[n][2] for n in names)/1e6,'MB')
show(sorted(names,key=lambda n:by[n][2])[3],limit=4)
show(sorted(names,key=lambda n:by[n][2])[len(names)//2],limit=4)
