"""Scratch: the fields of a particle system, and what the timelines of entrances have."""
import collections, json, pickle, time
import shade_probe
from game_files import Game
from game_parts import Parts
from unity_file import Reader

def keys(v, depth=0):
    if isinstance(v, dict): return {k: keys(x, depth + 1) for k, x in v.items()} if depth < 3 else "{" + ",".join(v)[:60] + "}"
    if isinstance(v, list): return [keys(v[0], depth + 1)] if v else []
    return v if isinstance(v, (int, float, bool, str)) else type(v).__name__
def main():
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()): shade_probe.main()
    d = pickle.load(open("/tmp/shade.pickle", "rb")); g = Game(); r = Reader(g); parts = Parts(g, r); cards = {c: n for n, cs in d["use"].items() for c in cs}
    done = False; tracks, assets, per, streams, align, sorts, exposed, comps = collections.Counter(), collections.Counter(), collections.defaultdict(set), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    order = sorted(d["found"], key=lambda n: d["found"][n][0]); t0 = time.time(); last = None; fails = collections.Counter()
    clipkeys = None; legacy = collections.Counter()
    for k, n in enumerate(order):
        name = parts.where[n]
        if len(parts._files) > 45: parts._files.clear()
        try: thing = parts.numbered(n, "GameObject"); file = parts.file(thing[0])
        except Exception as e: fails[repr(e)[:60]] += 1; continue
        todo = [thing[1]]
        while todo:
            p = todo.pop(); todo += file.children(p)
            for c in file._components(p):
                kind = file.kind(c)
                if kind == "ParticleSystem" and not done:
                    t = file.tree(c)
                    if t["NoiseModule"]["enabled"] and t["SubModule"]["enabled"]: print("SYSTEM", json.dumps(keys(t))); done = True
                elif kind == "ParticleSystemRenderer":
                    t = file.tree(c)
                    if not t.get("_seen") and not streams: print("RENDERER", json.dumps(keys(t))[:3000])
                    if t["m_UseCustomVertexStreams"]: streams[tuple(t["m_VertexStreams"]) if isinstance(t["m_VertexStreams"], list) else str(t["m_VertexStreams"])] += 1
                    else: streams["none"] += 1
                    align[(t["m_RenderMode"], t["m_RenderAlignment"])] += 1; sorts[bool(t["m_SortingFudge"])] += 1
                elif kind == "Animation":
                    t = file.tree(c)
                    for ref in t["m_Animations"]:
                        a = parts.follow(thing[0], ref); 
                        if a and clipkeys is None:
                            q = parts.tree(a); clipkeys = 1; print("CLIP", q["m_Name"], json.dumps(keys(q))[:2500])
                elif kind == "PlayableDirector":
                    t = file.tree(c); a = parts.follow(thing[0], t["m_PlayableAsset"]); comps[("state", t.get("m_InitialState"), "wrap", t.get("m_WrapMode"))] += 1
                    if not a: continue
                    trackrefs = list(parts.tree(a)["m_Tracks"]); base = a[0]
                    while trackrefs:
                        tr = parts.follow(base, trackrefs.pop()); 
                        if not tr: continue
                        q = parts.tree(tr); ab = parts.follow(tr[0], q["m_Script"]); s = parts.tree(ab)["m_ClassName"] if ab else "?"
                        tracks[s] += 1; per[s].add(n); trackrefs += q.get("m_Children", [])
                        for cl in q.get("m_Clips", [])[:3]:
                            pl = parts.follow(tr[0], cl["m_Asset"])
                            if pl:
                                z = parts.tree(pl); zs = parts.follow(pl[0], z["m_Script"]); cn = parts.tree(zs)["m_ClassName"] if zs else "?"
                                assets[(s, cn)] += 1
                                if s not in ("AnimationTrack", "ActivationTrack", "MaterialModifierTrack") and exposed[(s, cn)] < 1: exposed[(s, cn)] += 1; print("ASSET", s, cn, json.dumps(keys(z))[:700])
    print("DONE", round(time.time() - t0), "s", fails); print("TRACKS", [(a, b, len(per[a])) for a, b in tracks.most_common()]); print("ASSETS", assets.most_common(30)); print("STREAMS", streams.most_common(25)); print("ALIGN", align.most_common()); print("SORTS", sorts); print("DIRECTORS", comps.most_common(6))
