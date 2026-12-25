"""Scratch: how large the other texts are on Blizzard's own pictures."""
from whole import *
w = Whole(); C = w.C; random.seed(8)
F = {"WEAPON": "Weapon", "MINION": "Ally", "SPELL": "Ability", "HERO": "Hero", "LOCATION": "Location"}
WHERE = {"kind": (.86, .97, .25, .75), "kinds": (.84, .98, .25, .75), "cost": (.05, .22, 0, .26), "attack": (.82, .99, 0, .27), "health": (.82, .99, .73, 1)}
done = collections.Counter(); out = collections.defaultdict(list); nums = [n for n in w.lib if n in w.hsj and w.hsj[n]["set"] != "HERO_SKINS"]; random.shuffle(nums)
for num in nums:
    c = w.hsj[num]; f = F.get(c["type"]); r = c.get("races", [])
    if f not in ("Ally", "Ability", "Weapon"): continue
    want = {}
    if len(r) == 1: want["kind"] = KINDS.get(r[0], r[0].title())
    if len(r) == 2: want["kinds"] = "\n".join(KINDS.get(x, x.title()) for x in r)
    if c.get("spellSchool"): want["kind"] = c["spellSchool"].title()
    want["cost"] = str(c.get("cost")); 
    if "attack" in c: want["attack"] = str(c["attack"]); want["health"] = str(c.get("health") or c.get("durability"))
    want = {k: v for k, v in want.items() if done[f, k] < (12 if k in ("cost", "attack", "health") else 30)}
    if not want: continue
    try: o = w.theirs(num)
    except Exception: continue
    if (*o.shape[:2], False) not in STARTS: continue
    base = w.draw(c, C.white, text=False).copy(); H, W = o.shape[:2]; b0 = over(Image.fromarray(base)).astype(np.float32)
    for k, s in want.items():
        done[f, k] += 1; T = C.frames[f]["texts"][k]; ya, yb, xa, xb = WHERE[k]; y, x = slice(int(H * ya), int(H * yb)), slice(int(W * xa), int(W * xb)); theirs = o[y, x].astype(np.float32).sum(2); t = theirs - theirs.mean(); best = []
        for share in (np.arange(.7, 1.12, .02) if k.startswith("kind") else np.arange(.9, 1.1, .02)):
            for st in ((.075,) if k.startswith("kind") else (.03, .045, .06)):
                q = dict(T); q.pop("smallest", None); q["size"] = T["size"] * share; C.frames[f]["texts"][k] = q; C.fbo.use(); C.fbo.clear(0, 0, 0, 0); C.texts(f, {k: s}, set(), {k: st}); C.frames[f]["texts"][k] = T
                im = C.shot().astype(np.float32); a = im[..., 3:] / 255; full = im[..., :3] + b0 * (1 - a); full = np.dstack([full, np.full(full.shape[:2], 255)]).clip(0, 255).astype(np.uint8)
                back, _ = w.compare(o, full); m = back[y, x].astype(np.float32).sum(2); m -= m.mean(); best.append((float((m * t).sum() / np.sqrt((m * m).sum() * (t * t).sum())), round(float(share), 2), st))
        face = C.faces[T["font"]]; wide = max(sum(face.advance(ch) for ch in l) for l in s.split("\n")) * T["size"] / T["width"]; b = max(best); out[f, k].append((s.replace("\n", "/"), round(b[0], 3), b[1], b[2], round(wide, 3)))
    if all(done[f, k] >= 12 for f in ("Ally", "Ability", "Weapon") for k in ("cost",)) and done["Ally", "kinds"] >= 25 and done["Ability", "kind"] >= 25: break
for k, v in out.items():
    print("TEXT", *k, len(v), "shares", collections.Counter(x[2] for x in v).most_common(6), "outline", collections.Counter(x[3] for x in v).most_common(3))
    for x in sorted(set(v), key=lambda x: x[4])[:40]: print("TEXT     ", *x) if k[1].startswith("kind") else None
