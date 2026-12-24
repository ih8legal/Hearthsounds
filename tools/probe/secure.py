import urllib.request,time
def get(u,**h):
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)',**h}),timeout=20);b=r.read();return r.status,dict(r.headers),b,round(time.time()-t,2)
    except Exception as e: return repr(e),{},b'',round(time.time()-t,2)
for u in ['https://us.version.battle.net/v2/products/hsb/versions','https://us.version.battle.net/v2/products/hsb/cdns','http://us.patch.battle.net:1119/hsb/versions']:
    s,h,b,t=get(u);print('LOOKUP',u,s,t,len(b));[print('ROW',l) for l in b.decode(errors='ignore').splitlines() if l.startswith('us|') or l.startswith('Region') or l.startswith('Name')]
