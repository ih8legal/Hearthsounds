"""Scratch: whole diamond cards."""
import json, random, subprocess, sys, traceback, collections, os, time
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_draw import Painter as Models
from dia_all import every
from like import Like
if not os.path.exists("/tmp/cache/game-frames-d.json"): subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-d.json"], check=True)
D = Dia(); found = every(D); L = Like(path="/tmp/cache/game-frames-d.json"); M = Models(D, 768, L.gl); by = {c["id"]: c for c in L.hsj.values()}
print("CLEAR", collections.Counter(tuple(round(x, 3) for x in d["m_DiamondPlaneRTT_CearColor"].values()) for d in found.values()).most_common(40))
print("TYPES", collections.Counter((by.get(c) or {}).get("type") for c in found)); print("KEYS", collections.Counter(k for d in found.values() for k in d))
for c, d in sorted(found.items()):
    if any(k in d for k in ("m_DiamondPlaneRTT_Hand", "m_DiamondBackground_Hand", "m_DiamondPortraitTexturePath")): print("OWN", c, {k: d.get(k) for k in ("m_DiamondPlaneRTT_Hand", "m_DiamondBackground_Hand", "m_DiamondPortraitTexturePath") if k in d}, [round(x, 2) for x in d["m_DiamondPlaneRTT_CearColor"].values()])
ids = [c for c in sorted(found) if (by.get(c) or {}).get("type") == "MINION"]; random.seed(3); pick = ["TIME_609", "AV_100", "BE_557", *random.sample(ids, 33)]; ims = []
for card in pick:
    began = time.time()
    try:
        T = M.things(D.nodes(found[card]["guid"])); pic = M.draw(T, .5); a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = L.upload(pic[::-1].copy()); cc = [*found[card]["m_DiamondPlaneRTT_CearColor"].values()]; a["backdrop"] = (*cc[:3], 1.)
        L.frame(a, "diamond"); L.texts(a, "diamond"); im = Image.new("RGBA", L.size, (246, 230, 196, 255)); im.alpha_composite(Image.fromarray(L.shot())); ims.append(im.convert("RGB"))
        print("DONE", card, by[card]["name"], [t["mat"]["shader"]["name"] for t in T], "alpha", round(float(pic[..., 3].mean() / 255), 3), round(time.time() - began, 1), "s")
        if card in pick[:3]: shot("card-" + card, im, 85)
    except Exception: print("FAILED", card); traceback.print_exc()
for k in range(0, len(ims), 12):
    row = [np.hstack([np.asarray(i.resize((280, 385), Image.LANCZOS)) for i in (ims[k:k + 12] + [Image.new("RGB", (280, 385))] * 12)[r:r + 6]]) for r in (0, 6)]; shot(f"sheet{k // 12}", Image.fromarray(np.vstack(row)), 82)
