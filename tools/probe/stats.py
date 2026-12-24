"""Numbers about the whole list, to decide what the app needs."""
import collections,json
g=json.load(open('game-sounds.json'));ix=json.load(open('index.json'))
s=g['sounds'];print('SIZE MB',round(len(json.dumps(g,separators=(',',':')))/1e6,2),'servers',g['servers'],'bundles',len(g['bundles']),'max start',max(b[1] for b in g['bundles']))
print('NAMES',len(s),'no place',sum(v is None for v in s.values()),'packed',sum(bool(v) and len(v)>4 for v in s.values()))
low=collections.defaultdict(list)
for n in s: low[n.lower()].append(n)
print('SAME BUT FOR CASE',sum(len(v)>1 for v in low.values()),[v for v in low.values() if len(v)>1][:6])
want=sorted({f for c in ix['cards'] for r in c.get('sounds',[]) for f in r['f']})
have=[(f,s[low[f.lower()][0]]) for f in want if f.lower() in low]
print('LINKED',len(want),'in game',len(have),'with place',sum(bool(v) for _,v in have),'packed',sum(bool(v) and len(v)>4 for _,v in have))
size=sorted(v[3] for _,v in have if v);print('LINKED KB median',round(size[len(size)//2]/1024,1),'90%',round(size[int(len(size)*.9)]/1024,1),'max',round(size[-1]/1024),'total MB',round(sum(size)/1e6))
print('MOST BLOCKS',max((len(v)-6)//2 for _,v in have if v and len(v)>4))
h=collections.Counter(v[0] for _,v in have if v);a=collections.Counter(v[0] for v in s.values() if v)
print('HEADERS linked',len(h),'all',len(a));print('LINKED HEADERS',json.dumps(h.most_common()));print('ALL HEADERS',json.dumps(a.most_common()))
print('NO PLACE BUT LINKED',[f for f,v in have if not v][:20])
print('NOT IN GAME',[f for f in want if f.lower() not in low][:40])
