"""Scratch: draws many cards and compares them with Blizzard's own pictures."""
import base64, collections, io, json, random, sys
import cv2, numpy as np
from PIL import Image
from collect import load
from cards import Cards, about, CLASSES, GEMS
from match import align, get, library, over
def shot(name, image, quality=85):
    b = io.BytesIO(); image.convert("RGB").save(b, "JPEG", quality=quality); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
d = load(); lib = library(); C = Cards(d)
hsj = {c["dbfId"]: c for c in json.loads(get("https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"))}
gems = next(t for t in d["textures"].values() if t["name"] == "GenFX_RarityGems")["image"]
shot("gems", Image.fromarray(np.hstack([gems[..., :3], np.repeat(gems[..., 3:], 3, 2)])).resize((512, 256)))
runes = next(t for t in d["textures"].values() if t["name"] == "CardRunes_DeathKnight")["image"]; shot("runes", Image.fromarray(over(Image.fromarray(runes), (255, 0, 255))))
for f in ("Ally", "Ability", "Weapon", "Hero", "Location"):
    print("FRAME", f, len(C.frames[f]["parts"]), collections.Counter((p["paint"], *p.get("use", ()), *p.get("only", ())) for p in C.frames[f]["parts"]))
random.seed(3); groups = collections.defaultdict(list)
for num, ref in lib.items():
    c = hsj.get(num)
    if not c or c["set"] == "HERO_SKINS": continue
    tags = d["tags"].get(c["id"], {}); cl = c.get("classes") or [c.get("cardClass", "NEUTRAL")]
    key = (c["type"], min(len(cl), 3), c.get("rarity", "FREE"), "trade" if tags.get(1720) else "forge" if tags.get(2785) else "prep" if tags.get(4354) else "", "school" if c.get("spellSchool") else "", min(len(c.get("races", [])), 2), bool(c.get("runeCost")))
    groups[key].append(num)
pick = [n for g in groups.values() for n in random.sample(g, min(3, len(g)))]
print("GROUPS", len(groups), "PICK", len(pick))
def draw(c, art, golden=False):
    tags = d["tags"].get(c["id"], {}); frame, has = about(d, c, tags); cl = c.get("classes") or [c.get("cardClass", "NEUTRAL")]
    cl = [x for x in cl if x in CLASSES] or ["NEUTRAL"]; has |= {"school"} if c.get("spellSchool") else {"no school"}
    ref = d["own_marks"].get(c["id"]) or d["marks"].get(d["sets"].get(c["id"])); mark = ref and d["refs"].get(ref)
    return C.draw(frame, has, art, max([x for x in has if isinstance(x, int)], default=0), sum(([n] * tags.get(x, 0) for x, n in ((2196, "BLOOD"), (2197, "FROST"), (2198, "UNHOLY"))), []), cl if len(cl) < 3 else ["NEUTRAL"], mark=mark, gem=GEMS.get(c.get("rarity")))
rows, fits = [], collections.defaultdict(list)
for num in pick:
    c = hsj[num]; ref = lib[num]
    try: o = over(Image.open(io.BytesIO(get(ref["image"])))); art = np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{c['id']}.jpg"))).convert("RGBA"))
    except Exception as e: print("MISSING", num, c["name"], repr(e)[:80]); continue
    t = C.gl.texture((art.shape[1], art.shape[0]), 4, art[::-1].tobytes()); t.build_mipmaps()
    mine = over(Image.fromarray(draw(c, t))); t.release(); H, W = o.shape[:2]
    try: best = max((align(mine, o, (s, x, y)) for s, x, y in (((1.9, 34, 99), (1.9, 60, 99)) if (H, W) != (518, 375) else ((1.8918, 63, 99), (1.84, 62, 112)))), key=lambda r: r[0])
    except cv2.error: print("NOFIT", num, c["name"]); continue
    back = cv2.warpAffine(mine, best[1], (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP); diff = np.abs(back.astype(int) - o).max(2)
    fits[c["type"], H, W].append([best[1][0, 0], best[1][1, 1], best[1][0, 2], best[1][1, 2]])
    rows.append((float((diff > 48).mean()), num, c["name"], c["type"], c.get("classes") or c.get("cardClass"), c.get("rarity"), c["set"], c.get("races"), c.get("spellSchool"), round(best[0], 3), o, back, diff))
for k, v in fits.items(): print("PLACE", k, len(v), np.median(v, 0).round(4).tolist(), np.std(v, 0).round(4).tolist())
rows.sort(key=lambda r: -r[0])
for r in rows[:45]: print("WORST", round(r[0], 4), *r[1:10])
print("MEDIAN", np.median([r[0] for r in rows]), len(rows))
def sheet(rs):
    out = []
    for r in rs: out.append(np.hstack([cv2.resize(x, (300, 414)) for x in (r[10], r[11], np.repeat(r[12][..., None], 3, 2).astype(np.uint8))]))
    return Image.fromarray(np.vstack([np.hstack(out[i:i + 3]) for i in range(0, len(out) // 3 * 3, 3)]))
seen, some = set(), []
for r in rows:
    k = (r[3], str(r[4])[:12] if isinstance(r[4], list) else "", r[7] is not None, r[8] is not None)
    if k not in seen: seen.add(k); some.append(r)
shot("worst", sheet(some[:12]), 80)
