"""Scratch: how wide names are on Blizzard's own pictures."""
from whole import *
from lettering import layout, parse, picture
w = Whole(); C = w.C; random.seed(4); d = w.d
belwe = next(f for f in C.faces.values() if abs(f.up - 23.47265625 / 24) < 1e-6)
print("BELWE", {k: v for k, v in next(t for t in d["fonts"].values() if t["m_Name"] == "Belwe").items() if k in ("m_KerningValues", "m_Kerning", "m_Tracking", "m_FontRenderingMode")})
def names(kind, golden=False):
    nums = [n for n in w.lib if n in w.hsj and w.hsj[n]["type"] == kind and w.hsj[n]["set"] != "HERO_SKINS" and (not golden or w.lib[n]["imageGold"])]; random.shuffle(nums); return nums
rows = []
for kind, y0, y1 in (("WEAPON", .5, .575), ("MINION", .48, .62), ("SPELL", .46, .58)):
    done = 0
    for num in names(kind):
        c = w.hsj[num]
        try: o = w.theirs(num)
        except Exception: continue
        if (*o.shape[:2], False) not in STARTS: continue
        done += 1
        if done > (60 if kind == "WEAPON" else 45): break
        f = {"WEAPON": "Weapon", "MINION": "Ally", "SPELL": "Ability"}[kind]; T = C.frames[f]["texts"]["name"]; face = C.faces[T["font"]]; lines, fixed = parse(c["name"])
        H, W = o.shape[:2]; base = w.draw(c, C.white, text=False); y = slice(int(H * y0), int(H * y1)); x = slice(int(W * .06), int(W * .94)); theirs = o[y, x].astype(np.float32).sum(2)
        real = sum(face.advance(ch, 1000) for ch in c["name"]); snap = sum(face.advance(ch) for ch in c["name"]); best = []
        for share in np.arange(.70, 1.12, .01):
            em = T["size"] * share; e = {"mesh": T.get("mesh")}
            # letters at their real widths, stretched to a trial width
            C.fbo.use(); w.draw(c, C.white, text=False); q = dict(T); q.pop("smallest", None)
            import lettering
            C.frames[f]["texts"]["name"] = {**q, "size": em}; C.texts(f, {"name": c["name"]}, set(), {"name": .075}); C.frames[f]["texts"]["name"] = T
            back, _ = w.compare(o, C.shot()); m = back[y, x].astype(np.float32).sum(2); m -= m.mean(); t = theirs - theirs.mean(); best.append((float((m * t).sum() / np.sqrt((m * m).sum() * (t * t).sum())), round(float(share), 3)))
        em, _ = layout(T, face, lines, fixed); b = max(best); rows.append([kind, c["name"], round(b[0], 3), b[1], round(em / T["size"], 4), round(real * T["size"] / T["width"], 3), round(snap * T["size"] / T["width"], 3)])
for r in rows: print("NAME", *r, sep=" | ")
