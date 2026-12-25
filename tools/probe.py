"""Scratch: whole cards from the list alone, in three moments."""
import gzip, json, os, pathlib, subprocess, sys, time, traceback
import numpy as np
from PIL import Image
from dia import shot
from like import Like
import model_like
from model_like import Show
if not os.path.exists("/tmp/cache/game-frames-d.json"): subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-d.json"], check=True)
t = time.time(); subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True); print("TOOK", round(time.time() - t))
raw = pathlib.Path("/tmp/cache/diamonds-list.json").read_text(); print("SIZE", len(raw), len(gzip.compress(raw.encode())))
L = Like(path="/tmp/cache/game-frames-d.json"); S = Show("/tmp/cache/diamonds-list.json", L.gl); by = {c["id"]: c for c in L.hsj.values()}; ims = []; seen = set()
def card_at(card, at, sec=None):
    m = S.d["models"][S.d["cards"][card]]; a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = S.draw(m, at, at if sec is None else sec); a["backdrop"] = (*m["backdrop"], 1.)
    for k in ("plane", "wall"):
        if k in m: a[k] = L.own(S.points(m[k]))
    L.frame(a, "diamond"); L.texts(a, "diamond"); im = Image.new("RGBA", L.size, (246, 230, 196, 255)); im.alpha_composite(Image.fromarray(L.shot())); return im.convert("RGB")
for card, n in sorted(S.d["cards"].items()):
    if n in seen: continue
    seen.add(n); m = S.d["models"][n]
    try: ims += [(card, card_at(card, max(m.get("idle", [0, 0])[1] + 1.4, m["length"] * .74)))]
    except Exception: print("FAILED", card); traceback.print_exc(limit=4)
for k in range(0, len(ims), 40):
    r = ims[k:k + 40]; print("SHEET", k // 40, [c for c, _ in r]); r = [i.resize((196, 270), Image.LANCZOS) for _, i in r] + [Image.new("RGB", (196, 270))] * 40; shot(f"list{k // 40}", Image.fromarray(np.vstack([np.hstack([np.asarray(i) for i in r[j:j + 10]]) for j in (0, 10, 20, 30)])), 80)
# the mask on everything, or only on the alpha
old = model_like.fragment; tiles = []
for how in ("all", "alpha"):
    model_like.fragment = (lambda p: old(p).replace("  t *= texture(maskT, ", "  t.a *= texture(maskT, ")) if how == "alpha" else old
    tiles.append(np.hstack([np.asarray(card_at(c, at).crop((0, 0, 840, 640)).resize((420, 320))) for c, at in (("BAR_048", 1.), ("BAR_048", 2.3), ("BE_790", 7.4), ("SW_081", 2.), ("DMF_188", 3.))]))
shot("masks", Image.fromarray(np.vstack(tiles)), 85)
