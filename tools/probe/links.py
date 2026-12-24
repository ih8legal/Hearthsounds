"""Checks that the sounds linked by name are on the server the test builds use."""
import collections,concurrent.futures as cf,json,random,urllib.request,urllib.parse,urllib.error
old={c['id']:c for c in json.load(open('old.json'))['cards']};ix=json.load(open('new.json'))
new=[c for c in ix['cards'] if c.get('sounds') and not old[c['id']].get('sounds')]
print('NEW CARDS WITH SOUNDS',len(new),collections.Counter(c['set'] for c in new).most_common(6))
be=[c for c in ix['cards'] if c['set']=='BE'];print('BE',len(be),'with',sum(bool(c.get('sounds')) for c in be))
rows=[(c['id'],r['l'],f) for c in new for r in c['sounds'] for f in r['f']];print('FILES',len(rows))
for c in new[:4]+new[-3:]: print('  ',c['name'],[r['l'] for r in c['sounds']][:14])
print('LABELS',collections.Counter(r['l'].rstrip(' 0123456789') for c in new for r in c['sounds']).most_common(60))
random.seed(1);pick=random.sample(rows,min(160,len(rows)))
def ok(r):
    f=r[2];p=[ix['voice'],ix['effects']];p=p if f.upper().startswith('VO') else p[::-1]
    for b in p:
        try: urllib.request.urlopen(urllib.request.Request(b+urllib.parse.quote(f)+ix['ext'],method='HEAD',headers={'User-Agent':'Hearthsounds (+https://github.com/ih8legal/Hearthsounds)'}),timeout=30);return True
        except urllib.error.HTTPError: pass
    return False
with cf.ThreadPoolExecutor(6) as ex: res=list(ex.map(ok,pick))
print('CHECKED',len(res),'THERE',sum(res),'MISSING',[r for r,o in zip(pick,res) if not o][:30])
