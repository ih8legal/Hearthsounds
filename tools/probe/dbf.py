"""Which cards the game calls collectible, and what it knows about characters."""
import collections,json,re,sys,urllib.request,gzip,warnings
sys.path.insert(0,'app-repo/tools')
from game_files import Game
import UnityPy,UnityPy.config
warnings.simplefilter('ignore')
g=Game().open('Windows','enUS','Production');by={f[0].replace('\\','/').split('/')[-1]:f for f in g.files}
level=next(f for f in g.files if f[0].endswith('/level0'));UnityPy.config.FALLBACK_UNITY_VERSION=re.search(rb'\d{4}\.\d+\.\d+[abfp]\d+',g.read(level)).group().decode()
T={}
for o in UnityPy.load(g.read(by['dbf.unity3d'])).objects:
    if o.type.name=='MonoBehaviour':
        x=o.read_typetree()
        if x['m_Name'] in('CARD','CARD_TAG','CHARACTER','CARD_HERO','CLASS','CARD_SET'): T[x['m_Name']]=next(v for v in x.values() if isinstance(v,list))
print('TABLES',{k:len(v) for k,v in T.items()})
card={c['m_ID']:c for c in T['CARD']};mini={k:c['m_noteMiniGuid'] for k,c in card.items()}
tags=collections.defaultdict(dict)
for t in T['CARD_TAG']:
    if not t['m_isReferenceTag']: tags[t['m_cardId']][t['m_tagId']]=t['m_tagValue']
coll={mini[k] for k,v in tags.items() if v.get(321) and k in mini}
ix=json.loads(gzip.decompress(urllib.request.urlopen(urllib.request.Request('https://raw.githubusercontent.com/ih8legal/Hearthsounds/card-list/index.json.gz')).read()))
ids={c['id'] for c in ix['cards']};print('COLLECTIBLE',len(coll),'ours',len(ids),'ours but not collectible',sorted(ids-coll)[:20])
print('EXTRA',collections.Counter(re.sub(r'_.*','',i) for i in coll-ids).most_common(25))
print('CHARACTER',json.dumps(T.get('CHARACTER',[])[:3],ensure_ascii=False)[:900])
who=collections.defaultdict(list)
for k,v in tags.items():
    if 2839 in v and k in mini: who[v[2839]].append((mini[k],card[k]['m_name']['m_locValues'][0]))
print('WHO',len(who));
for n in sorted(who)[:14]+[61,82,85,190,73,513,42,429]: print('WHO',n,who[n][:7])
print('NO TAG',[ (i) for i in sorted(ids) if i.startswith('HERO_') and not any(i==m for v in who.values() for m,_ in v)][:20])
print('CARD FIELDS',list(T['CARD'][0]))
print('CLASS',json.dumps(T.get('CLASS',[])[:14],ensure_ascii=False)[:1200])
