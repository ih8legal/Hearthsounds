"""Scratch: which paints all diamond models use, and how."""
import json, traceback, collections, time
import numpy as np
from dia import Dia
from dia_draw import Painter as Models
from dia_all import every
D = Dia(); found = every(D); M = Models(D, 64)
use, blends, keys, vals, parts, cols, texs = (collections.defaultdict(collections.Counter) for _ in range(7)); sizes = {}; pshaders = collections.Counter(); info = {}
for card in sorted(found):
    if card.startswith("HERO"): continue
    try:
        nodes = D.nodes(found[card]["guid"]); T = M.things(nodes); tx = {}; me = {}
        for t in T:
            q = t["mat"]; s = q["shader"]; n = s["name"]; use[n][card] += 1; p = s["passes"][0]; num = lambda v: q["f"].get(v, v) if isinstance(v, str) else v
            blends[n][(tuple(num(b) for b in p["blend"]), num(p["zwrite"]), num(p["cull"]), num(p["ztest"]), len(s["passes"]), t["queue"])] += 1; keys[n][tuple(q["keys"] or ()) if not isinstance(q["keys"], str) else q["keys"]] += 1
            for k in s["defaults"]:
                if k in q["f"]: vals[n][(k, round(q["f"][k], 3))] += 1
                if k in q["c"]: cols[n][(k, tuple(round(x, 2) for x in q["c"][k]))] += 1
                if k in q["tex"]: texs[n][(k, q["tex"][k][1] != [1, 1] or q["tex"][k][2] != [0, 0])] += 1
            for k, x in q["tex"].items():
                if k in s["defaults"]: tx[x[0]] = 1
            me[t["node"]["mesh"]] = t["mesh"]["n"]
            if t["node"].get("va"): tx[D.parts.follow(t["node"]["file"], t["node"]["va"]["AnimationTexture"])] = 2
        kb = 0; fm = collections.Counter()
        for x in tx:
            r = D.parts.tree(x); fm[(r["m_Width"], r["m_Height"], r["m_TextureFormat"])] += 1; kb += (r.get("m_StreamData") or {}).get("size", 0) or r.get("m_CompleteImageSize", 0)
        ps = [n for n in nodes if n["on"] and n.get("ParticleSystemRenderer") and n["ParticleSystemRenderer"]["m_Enabled"]]
        for n in ps:
            r = n["ParticleSystemRenderer"]; mt = [D.mat(D.parts.follow(n["file"], x)) for x in r["m_Materials"] if x["m_PathID"]]; pshaders[(mt[0]["shader"]["name"] if mt and mt[0] and mt[0]["shader"] else None, r["m_RenderMode"])] += 1
        vas = [n["va"] for n in nodes if n.get("va") and n["on"]]
        print("MODEL", card, "meshes", len(me), "points", sum(me.values()), "layers", len(T), "textures", dict(fm), "MB", round(kb / 1e6, 1), "particles", len(ps), "va", [(v["VertexCount"], v["RecordedFrameCount"], v["OriginalFrameCount"], v["OriginalFPS"], v["AnimationSpeed"], [(a["name"], a["frameRange"]["x"], a["frameRange"]["y"]) for a in v["AnimationData"]]) for v in vas], "anim", sum(1 for n in nodes if n["on"] and n.get("Animator")), "dir", sum(1 for n in nodes if n.get("PlayableDirector")), "static with VAT", sum(1 for t in T if t["node"].get("va") is None and t["mat"]["shader"]["name"].startswith("VAT/") and "Mask" not in t["node"]["name"]))
    except Exception: print("FAILED", card); traceback.print_exc()
for n in sorted(use, key=lambda n: -len(use[n])):
    print("SHADER", n, len(use[n]), "models", sum(use[n].values()), "times; e.g.", list(use[n])[:6]); print("  STATE", blends[n].most_common(8)); print("  KEYS", keys[n].most_common(6)); print("  TEX", dict(texs[n]))
    v = collections.defaultdict(dict)
    for (k, x), c in vals[n].items(): v[k][x] = c
    for k, d in v.items(): print("  F", k, dict(sorted(d.items(), key=lambda i: -i[1])[:9]), len(d))
    v = collections.defaultdict(dict)
    for (k, x), c in cols[n].items(): v[k][x] = c
    for k, d in v.items(): print("  C", k, dict(sorted(d.items(), key=lambda i: -i[1])[:6]), len(d))
print("PARTICLES", pshaders.most_common(30))
