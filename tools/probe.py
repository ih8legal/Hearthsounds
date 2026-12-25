"""Scratch: whole cards from the list alone, in three moments."""
import json, os, pathlib, subprocess, sys, time, traceback
import numpy as np
from PIL import Image
from dia import shot
from like import Like
from model_like import Show
if not os.path.exists("/tmp/cache/game-frames-d.json"): subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-d.json"], check=True)
t = time.time(); subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True); print("TOOK", round(time.time() - t))
L = Like(path="/tmp/cache/game-frames-d.json"); S = Show("/tmp/cache/diamonds-list.json", L.gl); by = {c["id"]: c for c in L.hsj.values()}; ims = []; seen = set()
def card_at(card, at, sec=None):
    m = S.d["models"][S.d["cards"][card]]; a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = S.draw(m, at, at if sec is None else sec); a["backdrop"] = (*m["backdrop"], 1.)
    for k in ("plane", "wall"):
        if k in m: a[k] = L.own(S.points(m[k]))
    L.frame(a, "diamond"); im = Image.new("RGBA", L.size, (246, 230, 196, 255)); im.alpha_composite(Image.fromarray(L.shot())); return im.convert("RGB").crop((0, 0, 840, 700)).resize((168, 140), Image.LANCZOS)
for card, n in sorted(S.d["cards"].items()):
    if n in seen: continue
    seen.add(n); m = S.d["models"][n]; e = m.get("idle", [0, 0])[1]; l = m["length"]
    try: ims.append((card, np.vstack([np.asarray(card_at(card, t)) for t in (l * .25, e + (l - e) * .2, e + (l - e) * .4, e + (l - e) * .75)])))
    except Exception: print("FAILED", card); traceback.print_exc(limit=4)
for k in range(0, len(ims), 24):
    r = ims[k:k + 24]; print("SHEET", k // 24, [c for c, _ in r]); r = [i for _, i in r] + [np.zeros((560, 168, 3), np.uint8)] * 24; shot(f"few{k // 24}", Image.fromarray(np.vstack([np.hstack(r[j:j + 12]) for j in (0, 12)])), 80)
