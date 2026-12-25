"""Scratch: how much room each kind of card takes."""
import json, numpy as np
from app_like import Painter
L = Painter.__new__(Painter)
import app_like
class P(Painter):
    def __init__(self): self.d = json.load(open("/tmp/cache/game-frames.json")); self.blobs = {}; self.loaded = 0
L = P()
def pts(n):
    if n < 0: return np.array([[-.5, -.5, 0], [.5, -.5, 0], [-.5, .5, 0], [.5, .5, 0]])
    m = L.d["meshes"][n]; piece, start, count, each = m["points"]; return np.frombuffer(L.piece(piece), np.uint8)[start:start + count * each].reshape(count, each)[:, :12].copy().view("<f4").astype(float)
for kind, versions in L.d["frames"].items():
    for version, f in versions.items():
        by = {}
        for p in f["parts"]:
            m = L.d["meshes"][p["mesh"]] if p["mesh"] >= 0 else None; v = pts(p["mesh"])
            if m: a, c = m["pieces"][min(p["piece"], len(m["pieces"]) - 1)]; q, s, z = m["corners"]; idx = np.frombuffer(L.piece(q), "<u4" if z == 4 else "<u2", a + c, s)[a:]; v = v[np.unique(idx)]
            w = np.c_[v, np.ones(len(v))] @ np.array(p["at"]).reshape(3, 4).T; key = "/".join(p.get("only", [])) or "-"
            if p["paint"] in ("shadow", "stain"): key += " (shadow)"
            lo, hi = w.min(0), w.max(0); o = by.get(key); by[key] = (np.minimum(lo, o[0]), np.maximum(hi, o[1])) if o else (lo, hi)
        lo = np.min([b[0] for b in by.values()], 0); hi = np.max([b[1] for b in by.values()], 0); print("BOX", kind, version, "x", lo[0].round(3), hi[0].round(3), "z", lo[2].round(3), hi[2].round(3), "|", " ".join(f"{k}:{a[0]:.2f}..{b[0]:.2f},{a[2]:.2f}..{b[2]:.2f}" for k, (a, b) in by.items() if a[0] < -1.02 or b[0] > 1.05 or a[2] < -1.35 or b[2] > 1.4))
        for n, t in f["texts"].items():
            if "mesh" not in t: print("  TEXT", n, "at", [round(t["at"][i], 2) for i in (3, 7, 11)], "w", t["width"], "h", t["height"], "size", t["size"], {k: t[k] for k in ("smallest", "share", "fills", "cut", "cutAtTop") if k in t}, "scale", [round(t["at"][i], 2) for i in (0, 9)])
