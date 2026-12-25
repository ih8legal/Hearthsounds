"""Scratch: hero skins, and the golden cards that differ most."""
from like import *
from match import align
L = Like()
for p in L.d["frames"]["SKIN"]["normal"]["parts"]: print("PART", json.dumps(p))
print("CLASSPARTS", [(k, v, i, p["mesh"], p["piece"]) for k, f in L.d["frames"].items() for v, fr in f.items() for i, p in enumerate(fr["parts"]) if "class" in p.get("use", ())])
out = []
for n in (103471, 104637):
    c = {**L.hsj[n], "type": "SKIN"}; o = L.theirs(n); art = L.art(c["id"]); im = L.draw(c, art); back, diff = L.compare(o, im, start=(1.384, 120, 156))
    x = slice(120, 284)
    for y in (100, 130, 160, 200, 250, 300, 350, 380, 400, 420, 440, 460): r = o[y:y + 6, x].reshape(-1, 3).astype(float); b = back[y:y + 6, x].reshape(-1, 3).astype(float); print("SKIN", n, y, "theirs", r.mean(0).round(), "ours", b.mean(0).round(), "ratio", (r.mean(0) / b.mean(0)).round(2))
    out.append(np.hstack([o, back, np.repeat(diff[..., None], 3, 2).astype(np.uint8)])); art.release()
shot("skin", Image.fromarray(np.vstack(out)), 85)
rows = []; random.seed(5); nums = [n for n in L.lib if n in L.hsj and L.hsj[n]["set"] != "HERO_SKINS"]
for n in [56098, 56292, 430, 49999, 47423, 46940] + random.sample([n for n in nums if L.lib[n]["imageGold"] and L.hsj[n]["type"] == "MINION"], 3):
    o = L.theirs(n, True); art = L.art(L.hsj[n]["id"]); im = L.draw(L.hsj[n], art, True); print("GOLD", n, L.hsj[n]["name"], o.shape)
    for q in ((1.8386, 62, 112.8), (1.9, 34, 99), (1.8918, 63.5, 99.2), (1.8386, 40, 90), (2.0, 50, 110)):
        try: cc, m = align(over(Image.fromarray(im)), o, q); print("  FIT", q, round(cc, 3), [round(float(x), 4) for x in (m[0, 0], m[0, 2], m[1, 2])])
        except cv2.error: print("  NOFIT", q)
    back, diff = L.compare(o, im, True, start=(1.8386, 62, 112.8)); rows.append(np.hstack([cv2.resize(x, (300, 414)) for x in (o, back, np.repeat(diff[..., None], 3, 2).astype(np.uint8))])); art.release()
shot("gold", Image.fromarray(np.vstack([np.hstack(rows[i:i + 3]) for i in range(0, 9, 3)])), 80)
