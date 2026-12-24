"""Reads a few small files with the changed download code: some from archives, some stored on their own."""
import sys,time,warnings
sys.path.insert(0,'app-repo/tools')
import game_files,game_sounds
t=time.time();g=game_files.Game();print('VERSION',g.version,'HOSTS',end=' ')
g.open('Windows','enUS','Production');print(g._hosts,'FILES',len(g.files),'IN ARCHIVES',len(g._places),round(time.time()-t,1),'s')
level=next(f for f in g.files if f[0].endswith('/level0'))
unity=game_sounds.UNITY_VERSION.search(g.read(level)).group().decode();print('UNITY',unity)
wanted=[f for f in g.files if game_sounds.wanted(f[0])];print('WANTED',len(wanted))
stored=lambda f:g._stored[f[1]] in g._places
inside=sorted((f for f in wanted if stored(f)),key=lambda f:f[2])[:3]
alone=sorted((f for f in wanted if not stored(f)),key=lambda f:f[2])[:3]
for kind,files in (('archive',inside),('alone',alone)):
    for f in files:
        d=g.read(f);n=game_sounds.names_in((d,unity));print('READ',kind,f[0],len(d),len(n),'sounds',n[:2])
# A first server that doesn't exist must not stop it.
g._hosts=['no-such-host.invalid']+g._hosts;d=g.read(alone[0]);print('READ with a dead first server',len(d)==alone[0][2])
