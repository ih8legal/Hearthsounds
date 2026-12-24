"""Looks at the game's own tables, and at the odd sound prefabs."""
import collections,json,re,sys,time,warnings
sys.path.insert(0,'app-repo/tools');sys.path.insert(0,'tools/probe')
from game_files import Game
import raw_links as r
import UnityPy,UnityPy.config
warnings.simplefilter('ignore')
def short(x,n=700):
    s=json.dumps(x,default=lambda b:repr(b)[:60],ensure_ascii=False);return s[:n]+(' …%d'%len(s) if len(s)>n else '')
g=Game().open('Windows','enUS','Production');by={f[0].replace('\\','/').split('/')[-1]:f for f in g.files}
level=next(f for f in g.files if f[0].endswith('/level0'));UnityPy.config.FALLBACK_UNITY_VERSION=re.search(rb'\d{4}\.\d+\.\d+[abfp]\d+',g.read(level)).group().decode()
t=time.time();env=UnityPy.load(g.read(by['dbf.unity3d']));print('DBF load',round(time.time()-t,1),collections.Counter(o.type.name for o in env.objects).most_common(5))
objs=[]
for o in env.objects:
    if o.type.name=='AssetBundle': names={v['asset']['m_PathID']:k for k,v in o.read_typetree()['m_Container']}
big=sorted(((o.byte_size,names.get(o.path_id,'?'),o) for o in env.objects if o.type.name in('MonoBehaviour','TextAsset')),key=lambda x:-x[0])
for s,n,o in big[:14]: print('TABLE',s,n,o.type.name)
print('ALL',[n.split('/')[-1] for _,n,_ in sorted(big,key=lambda x:x[1])][:400])
for want in ('card.asset','card_tag.asset','cardtag','character','hero'):
    for s,n,o in big:
        if n.split('/')[-1].lower()==want or (want in('cardtag','character') and want in n.lower()):
            t=time.time();x=o.read_typetree();rec=x.get('Records') or next((v for v in x.values() if isinstance(v,list)),[]);print('READ',n,len(rec),round(time.time()-t,1),'s',short(rec[:2],1500))
            if n.lower().endswith('card_tag.asset'):
                print('TAG FIELDS',list(rec[0]));tg=collections.Counter(e.get('m_tagId') for e in rec);print('COLLECTIBLE?',tg.get(321),'2839',tg.get(2839))
            break
# card xml, in case the tags live there
for n in by:
    if re.search('cardxml|carddefs',n,re.I): print('XML',n,by[n][2])
for f in g.files:
    if re.search(r'xml|CardDef',f[0]) and f[2]>1e6: print('BIG XML',f[0],f[2])
