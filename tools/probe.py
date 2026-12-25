"""Scratch: colors of points, skinned meshes, animators that move what can be seen."""
import collections, json, traceback
import numpy as np
from dia import Dia
from dia_draw import Painter as Models
from dia_all import every
D = Dia(); found = every(D); M = Models(D, 64); tint = collections.Counter(); cards = {}
for card, d in sorted(found.items()):
    if card.startswith("HERO"): continue
    try:
        nodes = D.nodes(d["guid"]); T = M.things(nodes); va = any(n.get("va") for n in nodes)
        for t in T:
            if 3 in t["mesh"]["has"]:
                c = t["mesh"]["col"][np.unique(t["mesh"]["subs"][t["sub"]])]
                if (c < .99).any(): tint[t["mat"]["shader"]["name"]] += 1; cards.setdefault(t["mat"]["shader"]["name"], []).append((card, t["node"]["name"], c.min(0).round(2).tolist(), c.max(0).round(2).tolist()))
        if not va: print("NO VAT", card, [(t["node"]["name"], t["node"].get("skinned"), t["mat"]["shader"]["name"]) for t in T][:8])
        sk = sorted({t["node"]["name"] for t in T if t["node"].get("skinned")})
        if sk: print("SKINNED", card, sk)
        an = [(n["name"], [k for k in ("Animator", "Animation") if k in n], sum(t["node"]["path"].startswith(n["path"]) for t in T)) for n in nodes if ("Animator" in n or "Animation" in n) and n["on"]]
        if any(a[2] for a in an): print("MOVES", card, an)
    except Exception: print("FAILED", card); traceback.print_exc()
print("TINTS", tint)
for s, l in cards.items(): print("TINT", s, len(l), l[:6])
for card in ("BAR_048", "EX1_298"):
    for t in M.things(D.nodes(found[card]["guid"])):
        n, q, m = t["node"], t["mat"], t["mesh"]; u = np.unique(m["subs"][t["sub"]]); print("THING", card, n["path"], t["sub"], q["name"], q["shader"]["name"], "blend", q["shader"]["passes"][0]["blend"], "cull", q["shader"]["passes"][0]["cull"], "zw", q["shader"]["passes"][0]["zwrite"], {k: v for k, v in q["f"].items() if "lend" in k or k in ("_Intensity", "_DistortionIntensity", "_ZWrite", "_Cull")}, "at", n["m"].round(3)[:3].tolist(), "uv", m["uv"][u].min(0).round(3).tolist(), m["uv"][u].max(0).round(3).tolist(), "col", m["col"][u].min(0).round(2).tolist(), "points", len(u), "has", m["has"], "pos", m["pos"][u].min(0).round(3).tolist(), m["pos"][u].max(0).round(3).tolist())
