"""Scratch: what decides which class is on the left."""
from whole import *
w = Whole(); C = w.C; d = w.d; ID = dict(zip((1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 14, 12), "DEATHKNIGHT DRUID HUNTER MAGE PALADIN PRIEST ROGUE SHAMAN WARLOCK WARRIOR DEMONHUNTER NEUTRAL".split()))
rows = []
for num in w.lib:
    c = w.hsj.get(num); cl = [x for x in (c or {}).get("classes", []) if x in CLASSES]
    if len(cl) != 2 or c["set"] == "HERO_SKINS": continue
    try: o, t = w.theirs(num), w.art(c["id"])
    except Exception: continue
    if (*o.shape[:2], False) not in STARTS: continue
    e = []
    for x in (cl, cl[::-1]): e.append(float((w.compare(o, w.draw({**c, "classes": x}, t, text=False))[1] > 40).mean()))
    left = cl[0] if e[0] < e[1] else cl[1]; tags = d["tags"].get(c["id"], {}); site = w.lib[num]
    rows.append((c["name"], c["set"], cl, left, round(abs(e[0] - e[1]), 3), c.get("cardClass"), ID.get(tags.get(199)), tags.get(476), tags.get(480), site.get("classId"), site.get("multiClassIds")))
for name, pick in (("cardClass", lambda r: r[5] == r[3]), ("tag", lambda r: r[6] == r[3]), ("site", lambda r: ID.get(r[9]) == r[3]), ("site multi first", lambda r: r[10] and ID.get(r[10][0]) == r[3])): print("RULE", name, sum(map(bool, map(pick, rows))), "of", len(rows))
tab = collections.defaultdict(collections.Counter)
for r in rows: tab[tuple(r[2])][r[3]] += 1
for k, v in sorted(tab.items()): print("TAB", *k, dict(v))
for r in rows:
    if len(tab[tuple(r[2])]) > 1: print("MIXED", *r)
