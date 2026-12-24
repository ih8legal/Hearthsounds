"""What kinds of files the game has."""
import collections,re,sys
sys.path.insert(0,'app-repo/tools')
from game_files import Game
g=Game().open('Windows','enUS','Production')
print('FILES',len(g.files),round(sum(f[2] for f in g.files)/1e9,1),'GB')
kinds=collections.defaultdict(list)
for n,k,s in g.files:
    b=n.replace('\\','/').split('/')[-1]
    m=re.match(r'(.+?)(?:-([0-9a-f]{8}))?((?:-[a-z_]+)*)-(\d+)\.unity3d$',b)
    kinds[(m.group(3) or '(none)') if m else 'other: '+re.sub(r'.*\.','.',b)].append((s,b))
for k,v in sorted(kinds.items(),key=lambda x:-sum(s for s,_ in x[1])): print('KIND',k,len(v),round(sum(s for s,_ in v)/1e6),'MB',[b for _,b in sorted(v,reverse=True)[:3]])
rest=[(s,b) for k,v in kinds.items() if 'audio' not in k and 'texture' not in k and 'movie' not in k for s,b in v if b.endswith('.unity3d')]
names=collections.Counter(re.sub(r'(-[0-9a-f]{8})?(-[a-z_]+)*-\d+\.unity3d$','',b) for _,b in rest)
size=collections.Counter()
for s,b in rest: size[re.sub(r'(-[0-9a-f]{8})?(-[a-z_]+)*-\d+\.unity3d$','',b)]+=s
print('GROUPS',len(names))
for n,c in sorted(names.items()): print('GROUP',n,c,round(size[n]/1e6,1),'MB')
for s,b in sorted((s,b) for k,v in kinds.items() for s,b in v if re.search(r'manifest|catalog|card_?def|dbf|cardxml',b,re.I)): print('SPECIAL',b,s)
for n,k,s in g.files:
    if not n.endswith('.unity3d'): print('OTHER',n,s)
