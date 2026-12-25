"""Scratch: what the numbers of the general effects paint mean, and how the flow maps look."""
import json, traceback, collections
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_all import every
D = Dia(); found = every(D); pairs = collections.defaultdict(collections.Counter); seen = set(); tiles = []; props = {}
GROUPS = {"_TextureType": "_TEXTURETYPE", "_SecondTexture": "_SECONDTEXTURE_", "_SecondTextureType": "_SECONDTEXTURETYPE", "_Coloring": "_COLORING", "_Dissolve": "_DISSOLVE", "_Scrolling": "_SCROLLING", "_VertexMask": "_VERTEXMASK", "_Fresnel": "_FRESNEL", "_DistanceFadeout": "_DISTANCE"}
for card in sorted(found):
    if card.startswith("HERO"): continue
    try:
        for n in D.nodes(found[card]["guid"]):
            r = n.get("ParticleSystemRenderer"); mats = n.get("mats") or ([D.parts.follow(n["file"], x) for x in r["m_Materials"] if x["m_PathID"]] if r else [])
            for x in mats:
                if not x or x in seen: continue
                seen.add(x); q = D.mat(x)
                if not q["shader"]: continue
                s = q["shader"]["name"]; props.setdefault(s, q["shader"]["defaults"])
                if s == "FX/CommonFX":
                    for f, k in GROUPS.items(): pairs[f][(q["f"].get(f), tuple(w for w in q["keys"] if w.startswith(k)))] += 1
                    pairs["blend"][(q["f"].get("_SrcBlendOutline"), q["f"].get("_DstBlendOutline"), q["f"].get("_PremultipliedRGBTexture"), "particles" if r else "mesh")] += 1
                if "Flowmap" in s and len(tiles) < 24 and not r:
                    row = [D.tex(q["tex"][k][0]) for k in ("_MainTex", "_EffectTex", "_FlowMapTex") if k in q["tex"]]
                    ims = [np.asarray(Image.fromarray(t["image"][..., :3]).resize((180, 180))) for t in row]; f = D.tex(q["tex"]["_FlowMapTex"][0])["image"]
                    ims += [np.repeat(np.asarray(Image.fromarray(f[..., c]).resize((180, 180)))[..., None], 3, 2) for c in (0, 1, 2, 3)]; tiles.append(np.hstack(ims)); print("FLOW", card, q["name"], [(t["name"], t["size"], t["format"]) for t in row], {k: [round(z, 3) for z in v] for k, v in q["c"].items() if k in q["shader"]["defaults"]})
    except Exception: print("FAILED", card); traceback.print_exc()
for f, c in pairs.items(): print("PAIR", f, c.most_common(14))
for s, d in props.items(): print("PROPS", s, json.dumps(d))
shot("flow", Image.fromarray(np.vstack(tiles[:12])), 70)
