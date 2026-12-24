"""Prints the names the game has for cards that have no sounds in the card list, to design labels."""
import collections,json,re
by={c[0].lower():c for c in json.load(open('clips.json'))}
ix=json.load(open('index.json'));ids={c['id'].lower():c for c in ix['cards']}
per=collections.defaultdict(list)
for k,c in by.items():
    for m in re.finditer(r'(?=(?:^|_)([a-z0-9]+(?:_[a-z0-9]+){1,2}?)(?=_|$))',k):
        if m.group(1) in ids: per[m.group(1)].append(c);break
for i,l in sorted(per.items()):
    c=ids[i]
    if c.get('sounds'): continue
    print('N',c['id'],c['type'],c['set'],'|',' '.join(f'{x[0]}:{x[2]}' for x in sorted(l)))
# How well would labels made from names match the ones Firestone gives?
