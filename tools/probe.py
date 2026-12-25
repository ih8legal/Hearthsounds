"""Scratch: whole cards with their texts."""
from whole import *
w = Whole(); random.seed(21); groups = collections.defaultdict(list)
for num in w.lib:
    c = w.hsj.get(num)
    if c and c["set"] != "HERO_SKINS": groups[c["type"], min(len(c.get("races", [])), 2), bool(c.get("spellSchool"))].append(num)
pick = [n for g in groups.values() for n in random.sample(g, min(14, len(g)))]
rows = []; tune = collections.defaultdict(list)
for num in pick:
    c = w.hsj[num]
    try: o, t = w.theirs(num), w.art(c["id"])
    except Exception as e: print("MISSING", num, repr(e)[:50]); continue
    if (*o.shape[:2], False) not in STARTS: continue
    back, diff = w.compare(o, w.draw(c, t)); rows.append((float((diff > 48).mean()), num, c["name"], c["type"], o, back, diff))
    if len(tune["name", .06]) < 40:
        H, W = o.shape[:2]
        for st in (.04, .06, .08, .1, .12, .14):
            b, df = w.compare(o, w.draw(c, t, stroke={k: st for k in ("name", "cost", "attack", "health", "kind", "kinds", "armor")}))
            y = slice(int(H * .5), int(H * .62)); tune["name", st].append(float(df[y, int(W * .15):int(W * .85)].mean())); tune["cost", st].append(float(df[int(H * .06):int(H * .2), :int(W * .22)].mean())); tune["low", st].append(float(df[int(H * .84):].mean()))
for k in ("name", "cost", "low"): print("TUNE", k, {st: round(float(np.mean(tune[k, st])), 3) for st in (.04, .06, .08, .1, .12, .14)})
rows.sort(key=lambda r: -r[0]); print("MEDIAN", np.median([r[0] for r in rows]), len(rows))
for r in rows[:25]: print("WORST", round(r[0], 4), *r[1:4])
def sheet(rs): 
    out = [np.hstack([cv2.resize(x, (375, 518)) for x in (r[4], r[5], np.repeat(r[6][..., None], 3, 2).astype(np.uint8))]) for r in rs]
    return Image.fromarray(np.vstack([np.hstack(out[i:i + 2]) for i in range(0, len(out) // 2 * 2, 2)]))
seen, some = set(), []
for r in rows[len(rows) // 3:]:
    if r[3] not in seen: seen.add(r[3]); some.append(r)
shot("typical", sheet((some + rows[-3:])[:6]), 85); shot("bad", sheet(rows[:6]), 80)
