"""Scratch: whole cards from the list alone."""
import gzip, json, os, pathlib, subprocess, sys, time, traceback
import numpy as np
from PIL import Image
from dia import shot
from like import Like
from model_like import Show
if not os.path.exists("/tmp/cache/game-frames-d.json"): subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-d.json"], check=True)
t = time.time(); subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=False); print("TOOK", round(time.time() - t))
raw = pathlib.Path("/tmp/cache/diamonds-list.json").read_text(); print("SIZE", len(raw), len(gzip.compress(raw.encode())))
L = Like(path="/tmp/cache/game-frames-d.json"); S = Show("/tmp/cache/diamonds-list.json", L.gl); by = {c["id"]: c for c in L.hsj.values()}; ims = []; weights = []; seen = set()
for card, n in sorted(S.d["cards"].items()):
    if n in seen: continue
    seen.add(n); m = S.d["models"][n]; before = S.loaded
    try:
        for at in (1., max(m.get("idle", [0, 0])[1] + 1.4, m["length"] * .74)):
            a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = S.draw(m, at, at); a["backdrop"] = (*m["backdrop"], 1.)
            for k in ("plane", "wall"):
                if k in m: a[k] = L.own(S.points(m[k]))
            L.frame(a, "diamond"); L.texts(a, "diamond"); im = Image.new("RGBA", L.size, (246, 230, 196, 255)); im.alpha_composite(Image.fromarray(L.shot())); ims.append((card, im.convert("RGB")))
        weights.append((round((S.loaded - before) / 1e6, 2), card))
    except Exception: print("FAILED", card); traceback.print_exc(limit=4); ims += [(card, Image.new("RGB", L.size))] * (2 - len(ims) % 2 if len(ims) % 2 else 2)
print("LOADED MB", sorted(weights)[::6], sorted(weights)[-4:], sum(w for w, _ in weights))
for k in range(0, len(ims), 32):
    r = ims[k:k + 32]; print("SHEET", k // 32, [c for c, _ in r][::2]); r = [i.resize((196, 270), Image.LANCZOS) for _, i in r] + [Image.new("RGB", (196, 270))] * 32; shot(f"list{k // 32}", Image.fromarray(np.vstack([np.hstack([np.asarray(i) for i in r[j:j + 8]]) for j in (0, 8, 16, 24)])), 80)
