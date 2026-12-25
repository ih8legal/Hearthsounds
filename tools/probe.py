"""Scratch: compare many cards drawn from the tool's list with Blizzard's own pictures."""
import os, pathlib, subprocess, sys
os.makedirs("/tmp/cache", exist_ok=True); r = subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames.json"], check=True)
from like import *
from match import align
L = Like(); random.seed(int(os.environ.get("SEED", "31"))); print("LOADED", L.loaded)
def key(c, tags=()): return (c["type"], tuple(c.get("classes", [])[:2]) if len(c.get("classes", [])) == 2 else len(c.get("classes", [])), c.get("rarity"), bool(c.get("spellSchool")), min(len(c.get("races", [])), 2), bool(c.get("runeCost")), tuple(t for t in L.d["cards"].get(c["id"], {}).get("traits", [])))
groups = collections.defaultdict(list)
for num in L.lib:
    c = L.hsj.get(num)
    if c and c["set"] != "HERO_SKINS": groups[key(c)].append(num)
pick = [random.choice(g) for g in groups.values()]; rest = [n for g in groups.values() for n in g]; pick += random.sample(rest, 150)
rows, odd = [], {}
for num in dict.fromkeys(pick):
    c = L.hsj[num]
    try: o, t = L.theirs(num), L.art(c["id"])
    except Exception as e: print("MISSING", num, c["name"], repr(e)[:40]); continue
    im = L.draw(c, t); t.release(); start = STARTS.get((*o.shape[:2], False))
    if c["type"] in ("HERO", "LOCATION") or not start:
        try: cc, m = max((align(over(Image.fromarray(im)), o, s) for s in ((1.72, 60, 94), (1.9, 34, 99), (1.7, 56, 100))), key=lambda r: r[0])
        except cv2.error: print("NOFIT", num, c["name"], o.shape); continue
        start = (m[0, 0], m[0, 2], m[1, 2])
        if cc < .8: print("OTHER", num, c["name"], round(cc, 3)); continue
        odd.setdefault((c["type"], *o.shape[:2]), []).append([round(float(x), 3) for x in start])
    back, diff = L.compare(o, im, start=start); rows.append((float((diff > 60).mean()), num, c["name"], *key(c), o, back, diff))
print("LOADED", L.loaded)
for k, v in odd.items(): print("PLACE", k, len(v), np.median(v, 0).round(3).tolist())
rows.sort(key=lambda r: -r[0]); e = [r[0] for r in rows]; print("ERROR", len(e), "median", round(np.median(e), 4), "90%", round(np.quantile(e, .9), 4), "max", round(max(e), 4))
for r in rows[:40]: print("WORST", round(r[0], 4), *r[1:10])
def sheet(rs): 
    out = [np.hstack([cv2.resize(x, (300, 414)) for x in (r[-3], r[-2], np.repeat(r[-1][..., None], 3, 2).astype(np.uint8))]) for r in rs]
    return Image.fromarray(np.vstack([np.hstack(out[i:i + 3]) for i in range(0, len(out) // 3 * 3, 3)]))
shot("worst", sheet(rows[:15]), 80)
seen, some = set(), []
for r in rows[15:]:
    k = (r[3], isinstance(r[4], tuple), r[8], r[9])
    if k not in seen: seen.add(k); some.append(r)
shot("kinds", sheet(some[:18]), 80)
