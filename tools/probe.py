"""Scratch: which class is on which side, golden cards, and their class colors."""
import base64, collections, io, itertools, json, random, sys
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
RUNES = ((2196, "BLOOD"), (2197, "FROST"), (2198, "UNHOLY"))
def draw(c, art, golden=False, swap=False, tint=(1, 1, 1), without=()):
    tags = d["tags"].get(c["id"], {}); frame, has = about(d, c, tags); cl = c.get("classes") or [c.get("cardClass", "NEUTRAL")]
    cl = [x for x in cl if x in CLASSES] or ["NEUTRAL"]; has |= {"school"} if c.get("spellSchool") else {"no school"}
    ref = d["own_marks"].get(c["id"]) or d["marks"].get(d["sets"].get(c["id"])); mark = ref and d["refs"].get(ref)
    if swap: cl = cl[::-1]
    return C.draw(frame + "_Premium" * golden, has - set(without), art, max([x for x in has if isinstance(x, int)], default=0), sum(([n] * tags.get(x, 0) for x, n in RUNES), []), cl if len(cl) < 3 else ["NEUTRAL"], mark=mark, gem=GEMS.get(c.get("rarity")), tints=(tint,))
def load_both(num, golden=False):
    c = hsj[num]; o = over(Image.open(io.BytesIO(get(lib[num]["imageGold" if golden else "image"])))); art = np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{c['id']}.jpg"))).convert("RGBA"))
    t = C.gl.texture((art.shape[1], art.shape[0]), 4, art[::-1].tobytes()); t.build_mipmaps(); return c, o, t
STARTS = {(518, 375, False): ((1.8918, 63.5, 99.2),), (558, 404, False): ((1.9, 34.2, 99),), (518, 375, True): ((1.8386, 62, 112.8),)}
def compare(o, im, golden=False):
    s = STARTS[(*o.shape[:2], golden)][0]; m = np.array([[s[0], 0, s[1]], [0, s[0], s[2]]], np.float32); H, W = o.shape[:2]
    back = cv2.warpAffine(over(Image.fromarray(im)), m, (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP); return back, np.abs(back.astype(int) - o).max(2)
random.seed(5); pairs = collections.defaultdict(list)
for num in lib:
    c = hsj.get(num); cl = [x for x in (c or {}).get("classes", []) if x in CLASSES]
    if len(cl) == 2 and c["set"] != "HERO_SKINS": pairs[tuple(cl)].append(num)
table = []
for pair, nums in sorted(pairs.items()):
    votes = []
    for num in random.sample(nums, min(3, len(nums))):
        try: c, o, t = load_both(num)
        except Exception as e: continue
        if (*o.shape[:2], False) not in STARTS: continue
        a, b = (float((compare(o, draw(c, t, swap=s))[1] > 40).mean()) for s in (False, True)); votes.append(round(b - a, 4))
    table.append((pair, len(nums), votes)); print("PAIR", *pair, len(nums), "left", (pair[1] if sum(votes) > 0 else pair[0]), votes)
print("PAIRS", len(table))
# golden cards: with or without the dragon's shadow, and the class colors
color = collections.defaultdict(list); best = []
gold = [n for n in lib if lib[n]["imageGold"] and n in hsj and hsj[n]["type"] in ("MINION", "SPELL", "WEAPON")]
by = collections.defaultdict(list)
for n in gold: by[hsj[n]["type"], hsj[n].get("cardClass"), hsj[n].get("rarity") == "LEGENDARY"].append(n)
for k, nums in by.items():
    for num in random.sample(nums, min(3, len(nums))):
        try: c, o, t = load_both(num, True)
        except Exception as e: print("MISSING", num, repr(e)[:60]); continue
        if o.shape[:2] != (518, 375): print("SIZE", num, o.shape); continue
        one = compare(o, draw(c, t, True, tint=(1, 1, 1)), True)[0].astype(float); two = compare(o, draw(c, t, True, tint=(0, 0, 0)), True)[0].astype(float)
        m = cv2.erode((np.abs(one - two).max(2) > 60).astype(np.uint8), np.ones((3, 3))) > 0
        if m.sum() > 200: color[c.get("cardClass")].append([float(np.median(o[..., i][m] / np.maximum(one[..., i][m], 1))) for i in range(3)])
        tint = np.median(color[c.get("cardClass")], 0) if color[c.get("cardClass")] else (1, 1, 1)
        back, diff = compare(o, draw(c, t, True, tint=tuple(tint)), True); best.append((float((diff > 48).mean()), num, c["name"], k, o, back, diff))
for k, v in color.items(): print("COLOR", k, len(v), np.median(v, 0).round(3).tolist(), np.std(v, 0).round(3).tolist())
best.sort(key=lambda r: -r[0])
for r in best[:12]: print("GOLD", round(r[0], 4), *r[1:4])
seen, some = set(), []
for r in best:
    if r[3] not in seen and (r[3][0], r[3][2]) not in [(s[3][0], s[3][2]) for s in some[-1:]]: seen.add(r[3]); some.append(r)
out = [np.hstack([cv2.resize(x, (300, 414)) for x in (r[4], r[5], np.repeat(r[6][..., None], 3, 2).astype(np.uint8))]) for r in some[:9]]
shot("gold", Image.fromarray(np.vstack([np.hstack(out[i:i + 3]) for i in range(0, len(out) // 3 * 3, 3)])), 82)
