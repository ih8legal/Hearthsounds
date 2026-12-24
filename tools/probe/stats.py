"""What the finished card list looks like with the places in it."""
import collections,gzip,json,os
g=json.load(open('game-sounds.json'));raw=open('index.json','rb').read();ix=json.loads(raw);G=ix['game']
print('INDEX MB',round(len(raw)/1e6,2),'gz KB',len(gzip.compress(raw,9))//1000,'without game MB',round(len(json.dumps({k:v for k,v in ix.items() if k!='game'},separators=(',',':'),ensure_ascii=False).encode())/1e6,2),'gz',len(gzip.compress(json.dumps({k:v for k,v in ix.items() if k!='game'},separators=(',',':'),ensure_ascii=False).encode(),9))//1000)
print('GAME files',len(G['files']),'headers',len(G['headers']),'sounds',len(G['sounds']),'built',ix['built'])
rows=[(c,r) for c in ix['cards'] for r in c.get('sounds',[])]
lost=[(c['id'],r['l'],r['f']) for c,r in rows if not any(f in G['sounds'] for f in r['f'])]
part=sum(1 for c,r in rows if any(f in G['sounds'] for f in r['f']) and not all(f in G['sounds'] for f in r['f']))
have={c['id'] for c,r in rows};left={c['id'] for c,r in rows if any(f in G['sounds'] for f in r['f'])}
print('ROWS',len(rows),'gone without Firestone',len(lost),'missing a layer',part,'CARDS',len(have),'silent without Firestone',len(have-left),sorted(have-left)[:30])
print('LOST ROWS',lost[:12])
low={}
for n,v in g['sounds'].items(): low.setdefault(n.lower(),v)
by=collections.defaultdict(list)
for f in G['sounds']:
    v=g['sounds'].get(f) or low[f.lower()];by[v[0]].append(f)
for k,v in sorted(by.items(),key=lambda x:-len(x[1])): print('KIND',k,len(v),v[:2]+v[len(v)//2:len(v)//2+2])
packed=[f for f,v in G['sounds'].items() if len(v)>3];print('PACKED',len(packed),packed[:3],[f for f in packed if (len(G['sounds'][f])-5)//2>=4][:4])
own=[f for f in G['sounds'] if False];big=sorted(G['sounds'],key=lambda f:-G['sounds'][f][2])[:4];print('BIG',[(f,G['sounds'][f][2]) for f in big])
low_i={k['key'] for k in G['files'] if k['start']<4096};print('FILES ON THEIR OWN',len(low_i),'of',len(G['files']))
