"""Scratch: how far the scenes reach over their cards, and how a minion falls."""
import json
import numpy as np
from like import Like
from model_like import Show
L = Like(path="/tmp/cache/game-frames-d.json"); S = Show("/tmp/cache/diamonds-list.json", L.gl, size=512); by = {c["id"]: c for c in L.hsj.values()}
BOX = (-1.8, 1.8, -2.0, 2.2); W, H = L.size; x0, x1, z0, z1 = BOX
L.view = (2 / (x1 - x0), -(x1 + x0) / (x1 - x0), 2 / (z1 - z0), -(z1 + z0) / (z1 - z0))
def extent(card, at):
    m = S.d["models"][S.d["cards"][card]]; a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = S.draw(m, at, at); a["backdrop"] = (*m["backdrop"], 1.)
    for k in ("plane", "wall"):
        if k in m: a[k] = L.own(S.points(m[k]))
    L.frame(a, "diamond"); im = L.shot(); al = im[..., 3] > 25; h, w = al.shape; ys, xs = np.nonzero(al)
    full = (xs.min() / w * (x1 - x0) + x0, (xs.max() + 1) / w * (x1 - x0) + x0, z1 - (ys.max() + 1) / h * (z1 - z0), z1 - ys.min() / h * (z1 - z0))
    X = np.arange(w) / w * (x1 - x0) + x0; Z = z1 - np.arange(h) / h * (z1 - z0); out = al & ~((X[None] > -1.2) & (X[None] < 1.22) & (Z[:, None] > -1.61) & (Z[:, None] < 1.779)); return full, out.mean() / max(al.mean(), 1e-9)
seen = set()
for card, n in sorted(S.d["cards"].items()):
    if n in seen: continue
    seen.add(n); m = S.d["models"][n]
    try: r = [extent(card, m["length"] * k / 9) for k in range(9)]
    except Exception as e: print("FAILED", card, repr(e)[:100]); continue
    e = np.array([x for x, _ in r]); o = max(x for _, x in r); print("REACH" if o > 0 else "FITS", card, np.round([e[:, 0].min(), e[:, 1].max(), e[:, 2].min(), e[:, 3].max()], 2), "outside", round(100 * o, 2), "%", "own" if "plane" in m else "")
