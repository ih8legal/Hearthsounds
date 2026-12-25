"""Shows the two rare kinds of sound scripts, and how often delays and volumes differ."""
import collections,json,sys
sys.path.insert(0,'tools/probe/app')
import game_sounds as g, card_links as c
from game_files import Game,check,unpack
from unity_file import UnityFile
def work(job):
    file,stored,numbers,unity=job;t=UnityFile(check(file,unpack(stored)),unity);out={}
    for n in numbers:
        p=t.inside.get(n)
        if not p: continue
        for s in t.parts(p):
            if 'm_CardSoundData' in s:
                rare={k:v for k,v in s.items() if k not in('m_CardSoundData','m_CardSpecificVoDataList','m_CardSpecificVoData','m_MusicStingerData') and k not in BASE and isinstance(v,(dict,list))}
                src=s['m_CardSoundData']['m_AudioSource']['m_PathID'];a=t.tree(src) if src in t._things else {}
                out[n]=(round(s['m_CardSoundData']['m_DelaySec'],2),round(a.get('m_Volume',-1),2),round(a.get('m_Pitch',-1),2),rare or None)
    return out
BASE={'m_GameObject','m_Script','m_FacingOptions','m_source','m_BlockPowerProcessing','m_ObjectContainer','m_ZonesToDisable'}
if __name__=='__main__':
    G=Game();r=g.Reader(G);cards,where=c.read_manifest(r.one('asset_manifest.unity3d'));T=c.read_tables(r.one('dbf.unity3d'));cards={k:v for k,v in cards.items() if k in T.collectible}
    D={}
    for _,f in r.many('defs',set(cards.values()),where,g.definitions_in): D|=f
    M={}
    for _,f in r.many('more',{p for d in D.values() for _,p in d},where,work): M|=f
    print('DELAYS',collections.Counter(v[0] for v in M.values()).most_common(20));print('VOLUMES',collections.Counter(v[1] for v in M.values()).most_common(20));print('PITCH',collections.Counter(v[2] for v in M.values()).most_common(8))
    keys=collections.Counter(k for v in M.values() if v[3] for k in v[3]);print('RARE',keys.most_common(12));shown=set()
    for n,v in M.items():
        for k in (v[3] or {}):
            if (k,) not in shown and len(shown)<8: shown.add((k,));print('SHOW',k,json.dumps(v[3][k])[:900])
    rows=diff=vol=0;ex=[]
    for card,n in cards.items():
        m=collections.defaultdict(list)
        for moment,p in D.get(n,[]):
            if p in M and M[p][1]>=0: m[moment].append(M[p])
        for moment,x in m.items():
            if len(x)>1 and not moment.startswith('emote'):
                rows+=1;d=len({y[0] for y in x})>1;w=len({y[1] for y in x})>1;diff+=d;vol+=w
                if (d or w) and len(ex)<14: ex.append((card,moment,[y[:3] for y in x]))
    print('LAYERED',rows,'different delay',diff,'different volume',vol);[print('EX',e) for e in ex]
