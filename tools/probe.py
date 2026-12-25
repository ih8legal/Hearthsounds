"""Scratch: which parts get the class's own texture, and how bright a hero skin's art is."""
from like import *
import copy
L = Like(); base = {"MINION": "WARLOCK", "SPELL": "WARLOCK", "WEAPON": "WARLOCK", "HERO": "DRUID", "LOCATION": "MAGE"}
nums = [n for n in L.lib if n in L.hsj and L.hsj[n]["set"] != "HERO_SKINS"]; random.seed(4)
def place(kind, o, im):
    if (*o.shape[:2], False) in STARTS and kind in ("MINION", "SPELL", "WEAPON"): return STARTS[(*o.shape[:2], False)]
    cc, m = max((align(over(Image.fromarray(im)), o, q) for q in ((1.72, 60, 94), (1.739, 58, 94), (1.7, 53, 113), (1.9, 60, 100))), key=lambda r: r[0]); return m[0, 0], m[0, 2], m[1, 2]
from match import align
tally = collections.defaultdict(list)
for kind in base:
    parts = L.d["frames"][kind]["normal"]["parts"]; own = copy.deepcopy(parts)
    for cl in CL:
        some = [n for n in nums if L.hsj[n]["type"] == kind and L.hsj[n].get("cardClass") == cl and not L.hsj[n].get("classes")]
        for n in random.sample(some, min(2, len(some))):
            try: o = L.theirs(n); art = L.art(L.hsj[n]["id"])
            except Exception as e: continue
            c = L.hsj[n]; L.d["frames"][kind]["normal"]["parts"] = own; im = L.draw(c, art); s = place(kind, o, im); back, diff = L.compare(o, im, start=s)
            for i, p in enumerate(own):
                if "class" not in p.get("use", ()) or not L.about(c, art)["has"].issuperset(p.get("only", ())): continue
                other = copy.deepcopy(own); other[i]["use"] = [u for u in p["use"] if u != "class"]; other[i]["textures"][0][0] = L.d["classes"][kind][base[kind]][0]
                L.d["frames"][kind]["normal"]["parts"] = other; back2, diff2 = L.compare(o, L.draw(c, art), start=s)
                where = np.abs(back.astype(int) - back2).max(2) > 24
                if where.sum() > 30: tally[kind, i, p["mesh"], p["piece"], p["paint"], "/".join(p.get("only", ()))].append((cl, int(where.sum()), round(float(diff[where].mean())), round(float(diff2[where].mean()))))
            art.release()
    L.d["frames"][kind]["normal"]["parts"] = own
for k, v in sorted(tally.items()): print("PART", *k, "| own better", sum(a < b for *_, a, b in v), "game's better", sum(a > b for *_, a, b in v), "|", " ".join(f"{c[:4]}:{w}:{a}/{b}" for c, w, a, b in v if a > b))
for n in (103471, 104637):
    c = {**L.hsj[n], "type": "SKIN"}; o = L.theirs(n); art = L.art(c["id"]); im = L.draw(c, art); back, _ = L.compare(o, im, start=(1.384, 120, 156))
    x = slice(100, 300)
    for y in (100, 150, 200, 250, 300, 350, 400, 420, 440, 460, 480): r = o[y:y + 10, x].reshape(-1, 3).astype(float); b = back[y:y + 10, x].reshape(-1, 3).astype(float); print("SKIN", n, y, "theirs", r.mean(0).round(), "ours", b.mean(0).round(), "ratio", (r.mean(0) / b.mean(0)).round(2))
