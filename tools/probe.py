"""Scratch: how the art lies on each kind of card, and what each kind has to load."""
from like import *
L = Like.__new__(Like); Painter.__init__(L)
def points(n):
    m = L.d["meshes"][n]; piece, start, count, each = m["points"]; raw = np.frombuffer(L.piece(piece), np.uint8)[start:start + count * each].reshape(count, each)
    out = {"at": raw[:, :12].copy().view("<f4").astype(float)}
    for k in ("uv", "uv2"):
        if k in m: at, size = m[k]; out[k] = raw[:, at:at + 2 * size].copy().view("<f4" if size == 4 else "<f2").astype(float)
    p, s, z = m["corners"]; total = max(a + c for a, c in m["pieces"]); out["corners"] = np.frombuffer(L.piece(p), "<u4" if z == 4 else "<u2", total, s); return out, m
for kind, versions in L.d["frames"].items():
    for version, f in versions.items():
        for p in f["parts"]:
            if "art" not in p.get("use", ()): continue
            v, m = points(p["mesh"]); a, c = m["pieces"][p["piece"]]; k = np.unique(v["corners"][a:a + c]); at = np.c_[v["at"][k], np.ones(len(k))] @ np.array(p["at"]).reshape(3, 4).T
            uv = v["uv"][k] * p["textures"][0][1:3] + p["textures"][0][3:5]; A = np.c_[uv, np.ones(len(uv))]; fx, *_ = np.linalg.lstsq(A, at[:, 0], rcond=None); fz, *_ = np.linalg.lstsq(A, at[:, 2], rcond=None)
            print("ART", kind, version, p["paint"], p.get("only"), "tex", p["textures"], "col", p["colors"], "| x =", fx.round(4), "z =", fz.round(4), "off by", round(float(np.abs(A @ fx - at[:, 0]).max()), 4), round(float(np.abs(A @ fz - at[:, 2]).max()), 4), "uv", uv.min(0).round(3), uv.max(0).round(3), "y", at[:, 1].min().round(3), at[:, 1].max().round(3))
def size(place): return place[1]
for kind, versions in L.d["frames"].items():
    for version, f in versions.items():
        t, m = set(), set()
        for p in f["parts"]:
            only = set(p.get("only", ()))
            if only & {"runes", "tradeable", "forge", "prepare", "faction", "classes"}: continue
            for x in p["textures"]:
                if x and x[0] >= 0: t.add(x[0])
            if p["mesh"] >= 0: q = L.d["meshes"][p["mesh"]]; m |= {q["points"][0], q["corners"][0]}
        for x in f["texts"].values():
            if "mesh" in x: q = L.d["meshes"][x["mesh"]]; m |= {q["points"][0], q["corners"][0]}
            m.add(L.d["fonts"][x["font"]][0])
        own = L.d["classes"].get(kind, {}).get("MAGE", [None])[0]
        print("LOAD", kind, version, len(t), "textures", sum(size(L.d["textures"][x][6:]) for x in t) // 1000, "KB", sum(L.d["textures"][x][1] * L.d["textures"][x][2] * 4 for x in t) // 1000, "KB unpacked |", len(m), "pieces", sum(size(L.d["pieces"][x][1:]) for x in m) // 1000, "KB", sum(L.d["pieces"][x][4] if len(L.d["pieces"][x]) > 3 else L.d["pieces"][x][2] for x in m) // 1000, "KB unpacked | class", L.d["textures"][own][1:4] if own is not None else None, size(L.d["textures"][own][6:]) // 1000 if own is not None else 0, "KB")
print("FONTS", L.d["fonts"], [size(L.d["pieces"][f[0]][1:]) // 1000 for f in L.d["fonts"]])
big = sorted(((size(p[1:]) // 1000, i) for i, p in enumerate(L.d["pieces"])), reverse=True)[:12]; print("PIECES", len(L.d["pieces"]), big)
used = collections.Counter()
for i, m in enumerate(L.d["meshes"]):
    for n, at, *r in (m["points"], m["corners"]): pass
print("MESHES", [(i, m["points"][2], m["points"][3], sum(c for _, c in m["pieces"]) // 3) for i, m in enumerate(L.d["meshes"])])
