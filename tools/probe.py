"""Scratch: compare many cards drawn from the tool's list with Blizzard's own pictures."""
import os, pathlib, subprocess, sys
os.makedirs("/tmp/cache", exist_ok=True); r = subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames.json"], check=True)
from like import *
from match import align
L = Like(); random.seed(int(os.environ.get("SEED", "31"))); print("LOADED", L.loaded)
rows = []
def one(num, golden, start=None, kind=None):
    c = L.hsj[num]
    try: o, t = L.theirs(num, golden), L.art(c["id"])
    except Exception as e: print("MISSING", num, c["name"], repr(e)[:40]); return
    if kind: c = {**c, "type": kind}
    im = L.draw(c, t, golden); t.release(); s = STARTS.get((*o.shape[:2], golden))
    if c["type"] in ("HERO", "LOCATION", "SKIN") or not s:
        try: cc, m = max((align(over(Image.fromarray(im)), o, q) for q in ((1.72, 60, 94), (1.739, 58, 94), (1.9, 34, 99), (1.7, 53, 113), (1.4, 80, 150), (2.2, 10, 60))), key=lambda r: r[0])
        except cv2.error: print("NOFIT", num, c["name"], o.shape); return
        s = (m[0, 0], m[0, 2], m[1, 2]); print("PLACE", c["type"], c["name"], o.shape[:2], round(cc, 3), [round(float(x), 3) for x in s])
    back, diff = L.compare(o, im, golden, start=s); rows.append((float((diff > 60).mean()), num, c["name"], c["type"], golden, o, back, diff))
nums = [n for n in L.lib if n in L.hsj and L.hsj[n]["set"] != "HERO_SKINS"]
for k in ("LOCATION", "HERO"):
    for n in random.sample([n for n in nums if L.hsj[n]["type"] == k], 6): one(n, False)
one(103471, False, kind="SKIN"); one(104637, False, kind="SKIN")
two = [n for n in nums if len(L.hsj[n].get("races", [])) == 2]
for n in random.sample(two, 6): one(n, False)
for n in random.sample([n for n in nums if L.lib[n]["imageGold"] and L.hsj[n]["type"] in ("MINION", "SPELL", "WEAPON", "HERO")], 40): one(n, True)
e = [r[0] for r in rows]; print("ERROR", len(e), "median", round(np.median(e), 4))
for r in sorted(rows, key=lambda r: -r[0])[:12]: print("WORST", round(r[0], 4), *r[1:5])
def sheet(rs):
    out = [np.hstack([cv2.resize(x, (300, 414)) for x in (r[-3], r[-2], np.repeat(r[-1][..., None], 3, 2).astype(np.uint8))]) for r in rs]
    return Image.fromarray(np.vstack([np.hstack(out[i:i + 3]) for i in range(0, len(out) // 3 * 3, 3)]))
shot("special", sheet([r for r in rows if not r[4]][:18]), 80)
