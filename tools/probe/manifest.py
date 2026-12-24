import re,collections,json,UnityPy,UnityPy.config
from game import Game
g=Game();win=g.pick('Windows','enUS','Production')
c=[f for f in win if re.search(r'manifest|catalog|asset_?map|dbf|index',f[0],re.I)]
print('CAND',[(f[0],round(f[2]/1e6,2)) for f in c][:60])
ggm=[f for f in win if f[0].endswith('level0')][0];g.index([g.ekey[f[1]] for f in c+[ggm]])
UnityPy.config.FALLBACK_UNITY_VERSION=re.search(rb'\d{4}\.\d+\.\d+[abfp]\d+',g.read(ggm)).group().decode()
import warnings;warnings.simplefilter('ignore')
for f in c:
    if f[2]>60e6: continue
    d=g.read(f);hits=len(re.findall(rb'VO_BE_732',d))
    print('FILE',f[0],len(d),'raw hits',hits,d[:24])
    if d[:7]!=b'UnityFS': continue
    env=UnityPy.load(d);print('  TYPES',dict(collections.Counter(o.type.name for o in env.objects)))
    for o in env.objects:
        raw=o.get_raw_data()
        for pat in (rb'VO_BE_732',rb'KronnTheImpaler'):
            m=re.search(pat,raw)
            if m: print('  HIT',o.type.name,len(raw),'count',len(re.findall(pat,raw)),raw[max(0,m.start()-90):m.start()+110])
