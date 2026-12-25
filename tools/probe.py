"""Scratch: the list as it is now, against Blizzard's pictures."""
from like import *
from match import align
L = Like(); random.seed(8)
print("CLASSPARTS", [(k, v, i, p["mesh"], p["piece"]) for k, f in L.d["frames"].items() for v, fr in f.items() for i, p in enumerate(fr["parts"]) if "class" in p.get("use", ())])
for p in L.d["frames"]["SKIN"]["normal"]["parts"]: print("PART", json.dumps(p))
rows = []
def one(num, golden=False, kind=None):
    c = L.hsj[num]
    try: o, t = L.theirs(num, golden), L.art(c["id"])
    except Exception as e: print("MISSING", num, c["name"], repr(e)[:40]); return
    if kind: c = {**c, "type": kind}
    im = L.draw(c, t, golden); s = STARTS.get((*o.shape[:2], golden))
    if c["type"] in ("HERO", "LOCATION", "SKIN") or not s:
        try: cc, m = max((align(over(Image.fromarray(im)), o, q) for q in ((1.72, 60, 94), (1.739, 58, 94), (1.9, 34, 99), (1.7, 53, 113), (1.4, 80, 150), (2.2, 10, 60))), key=lambda r: r[0])
        except cv2.error: print("NOFIT", num, c["name"], o.shape); t.release(); return
        s = (m[0, 0], m[0, 2], m[1, 2])
    back, diff = L.compare(o, im, golden, start=s); rows.append((float((diff > 60).mean()), num, c["name"], c["type"], golden, o, back, diff)); t.release()
nums = [n for n in L.lib if n in L.hsj and L.hsj[n]["set"] != "HERO_SKINS"]
two = [n for n in nums if len(L.hsj[n].get('races', [])) == 2]
for k, many in (("KINDS", 40), ("LOCATION", 40), ("HERO", 40), ("MINION", 50), ("SPELL", 50), ("WEAPON", 30)):
    start = len(rows)
    for n in random.sample(some := two if k == "KINDS" else [n for n in nums if L.hsj[n]["type"] == k], min(many, len(some))): one(n)
    e = [r[0] for r in rows[start:]]; print("ERROR", k, len(e), "median", round(np.median(e), 4), "90%", round(np.quantile(e, .9), 4), "max", round(max(e), 4))
    for r in sorted(rows[start:], key=lambda r: -r[0])[:5]: print("WORST", round(r[0], 4), *r[1:5])
one(103471, kind="SKIN"); one(104637, kind="SKIN")
for r in rows[-2:][:0]:
    o, b = r[-3], r[-2]; x = slice(120, 284)
    for y in (100, 130, 160, 200, 250, 300, 350, 380, 400, 420, 440, 460): p, q = (v[y:y + 6, x].reshape(-1, 3).astype(float).mean(0) for v in (o, b)); print("SKIN", r[1], y, "theirs", p.round(), "ours", q.round(), "ratio", (p / q).round(2))
def sheet(rs):
    out = [np.hstack([cv2.resize(x, (300, 414)) for x in (r[-3], r[-2], np.repeat(r[-1][..., None], 3, 2).astype(np.uint8))]) for r in rs]
    return Image.fromarray(np.vstack([np.hstack(out[i:i + 3]) for i in range(0, len(out) // 3 * 3, 3)]))
pick = [r for k in ("LOCATION", "HERO", "MINION") for r in sorted([r for r in rows if r[3] == k], key=lambda r: -r[0])[:3]]
shot("worst", sheet(pick + rows[-2:] + rows[:1]), 80)
