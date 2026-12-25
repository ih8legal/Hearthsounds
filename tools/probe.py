"""Scratch: how a hero skin's art is shaded."""
from like import *
from match import align
from app_like import dxt
L = Like(); parts = L.d["frames"]["SKIN"]["normal"]["parts"]
def points(n):
    m = L.d["meshes"][n]; piece, start, count, each = m["points"]; raw = np.frombuffer(L.piece(piece), np.uint8)[start:start + count * each].reshape(count, each)
    out = {"at": raw[:, :12].copy().view("<f4")}
    for k in ("uv", "uv2"):
        if k in m: at, size = m[k]; out[k] = raw[:, at:at + 2 * size].copy().view("<f4" if size == 4 else "<f2").astype(float)
    p, s, z = m["corners"]; total = max(a + c for a, c in m["pieces"]); out["corners"] = np.frombuffer(L.piece(p), "<u4" if z == 4 else "<u2", total, s); return out, m
def tex(n):
    file, w, h, kind, across, up, *place = L.d["textures"][n]; raw = L.fetch(file, place); im = dxt(raw, w, h, kind == 12) if kind in (10, 12) else np.frombuffer(raw, np.uint8).reshape(h, w, -1); print("TEXTURE", n, w, h, kind, across, up); return np.dstack([im, np.full((h, w), 255, np.uint8)]) if im.shape[2] == 3 else im
v, m = points(parts[1]["mesh"]); print("MESH", m)
for i, (a, c) in enumerate(m["pieces"]):
    k = np.unique(v["corners"][a:a + c]); print("PIECE", i, c // 3, "triangles", {n: (v[n][k].min(0).round(3).tolist(), v[n][k].max(0).round(3).tolist()) for n in ("at", "uv", "uv2") if n in v})
for p in parts:
    if p["mesh"] >= 0: q, mm = points(p["mesh"]); print("AT", p["mesh"], p["piece"], q["at"].min(0).round(2), q["at"].max(0).round(2))
t = tex(parts[1]["textures"][1][0]); im = t[::-1]; shot("frame", Image.fromarray(np.hstack([im[..., :3], np.repeat(im[..., 3:], 3, 2)])), 90)
n = 103471; c = {**L.hsj[n], "type": "SKIN"}; o = L.theirs(n); art = L.art(c["id"]); im = L.draw(c, art); cc, mt = align(over(Image.fromarray(im)), o, (1.4, 80, 150)); s = (mt[0, 0], mt[0, 2], mt[1, 2]); print("FIT", cc, s)
def bare(second):  # the art, or the second texture, with nothing else
    keep = copy.deepcopy(parts); keep[1]["paint"] = "bare"
    if second: keep[1]["use"] = []; keep[1]["textures"][0] = [parts[1]["textures"][1][0], 1, 1, 0, 0]
    L.d["frames"]["SKIN"]["normal"]["parts"] = keep[1:2]; r, _ = L.compare(o, L.draw(c, art), start=s); L.d["frames"]["SKIN"]["normal"]["parts"] = parts; return r
import copy
a = bare(False).astype(float); ratio = o.astype(float) / np.maximum(a, 1); ok = (a > 40).all(2) & (a < 250).all(2)
r = np.where(ok, ratio.mean(2), 0); shot("ratio", Image.fromarray(np.hstack([o, a.astype(np.uint8), np.repeat(np.clip(r * 200, 0, 255)[..., None], 3, 2).astype(np.uint8)])), 90)
for y in range(40, 500, 20): print("ROW", y, [round(float(np.median(r[y:y + 8, x:x + 20][ok[y:y + 8, x:x + 20]])) if ok[y:y + 8, x:x + 20].any() else -1, 2) for x in range(20, 400, 30)])
