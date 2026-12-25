"""Scratch: how large the texts are and where their lines end on Blizzard's own pictures."""
import base64, collections, io, json, random, sys
import cv2, numpy as np
from PIL import Image
from collect import load
from cards import Cards, about, CLASSES, GEMS
from match import get, library, over
from words import Font, plain, wrap, mask
d = load(); lib = library(); C = Cards(d); S0 = 300.0
hsj = {c["dbfId"]: c for c in json.loads(get("https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"))}
fonts = {t["m_Name"]: Font(bytes(x & 255 for x in t["m_FontData"])) for t in d["fonts"].values()}
F = fonts["FranklinGothic"]; LINE = 21.6015625 / 16
print("FONTS", {k: (len(f.data), round(f.advance("n"), 3)) for k, f in fonts.items()})
def draw(c, art):
    tags = d["tags"].get(c["id"], {}); frame, has = about(d, c, tags); cl = c.get("classes") or [c.get("cardClass", "NEUTRAL")]
    cl = [x for x in cl if x in CLASSES] or ["NEUTRAL"]; has |= {"school"} if c.get("spellSchool") else {"no school"}
    ref = d["own_marks"].get(c["id"]) or d["marks"].get(d["sets"].get(c["id"])); mark = ref and d["refs"].get(ref)
    return frame, C.draw(frame, has, art, max([x for x in has if isinstance(x, int)], default=0), sum(([n] * tags.get(x, 0) for x, n in ((2196, "BLOOD"), (2197, "FROST"), (2198, "UNHOLY"))), []), cl if len(cl) < 3 else ["NEUTRAL"], mark=mark, gem=GEMS.get(c.get("rarity")))
STARTS = {(518, 375): (1.8918, 63.5, 99.2), (558, 404): (1.9, 34.2, 99)}
random.seed(11); pool = [n for n in lib if n in hsj and hsj[n].get("text") and hsj[n]["set"] != "HERO_SKINS"]; random.shuffle(pool)
rows = []; white = C.white; count = collections.Counter()
for num in pool:
    c = hsj[num]
    if count[c["type"]] >= {"MINION": 150, "SPELL": 110, "WEAPON": 40, "LOCATION": 25, "HERO": 12}[c["type"]]: continue
    if any(x in c["text"] for x in "{@"): continue
    site = lib[num]["text"]  # the picture and the text must be from the same time
    o = over(Image.open(io.BytesIO(get(lib[num]["image"])))); H, W = o.shape[:2]
    if (H, W) not in STARTS: continue
    count[c["type"]] += 1
    s, tx, ty = STARTS[H, W]; frame, im = draw(c, white)
    back = cv2.warpAffine(over(Image.fromarray(im)), np.array([[s, 0, tx], [0, s, ty]], np.float32), (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP)
    T = C.frames[frame]["texts"]["text"]; at = T["at"]; k = (at[0] ** 2 + at[4] ** 2 + at[8] ** 2) ** .5; px = S0 / s
    cx, cy = ((at[3] + 1.35) * S0 - tx) / s, ((2.1 - at[11]) * S0 - ty) / s; w, h = T["width"] * k * px, T["height"] * k * px
    x0, y0, x1, y1 = int(cx - w / 2) - 6, int(cy - h / 2) - 6, int(cx + w / 2) + 6, int(cy + h / 2) + 6
    g = lambda a: cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)[y0:y1, x0:x1].astype(np.float32)
    ink = (g(back) - g(o)) if frame not in ("Weapon",) else (g(o) - g(back)); ink = np.clip(ink / 130, -0.3, 1)
    lines, fixed = plain(c); best = (-1,)
    for n in range(0, 14):
        em = T["size"] * k * px * 0.95 ** n; seen = set()
        for share in ([None] if fixed else np.linspace(0.62, 1.12, 26)):
            L = [w_ for w_ in ([sum(([(t, b)] for t, b in l), [])] for l in lines)] if False else wrap(lines, F, (lambda i: 1e9) if fixed else (lambda i, q=share: q * w / em))
            key = tuple(len(l) for l in L)
            if key in seen: continue
            seen.add(key); m = mask(L, F, em, em * LINE * T["lines"], (x1 - x0 - 8, y1 - y0 - 8), (cx - x0 - 4, cy - y0 - 4))
            if m.max() < .2: continue
            r = cv2.matchTemplate(ink, m, cv2.TM_CCOEFF_NORMED); _, v, _, p = cv2.minMaxLoc(r)
            if v > best[0]: best = (float(v), n, key, p[0] - 4, p[1] - 4, share, L, em)
    v, n, key, dx, dy, share, L, em = best
    tune = {}
    if any(b for l in lines for _, b in l) and v > .75:
        for bw in (0, .01, .02, .03, .04, .05):
            for bt in (0, .03, .06, .09, .12):
                m = mask(L, F, em, em * LINE * T["lines"], (x1 - x0 - 8, y1 - y0 - 8), (cx - x0 - 4, cy - y0 - 4), bw, bt); tune[f"{bw} {bt}"] = round(float(cv2.matchTemplate(ink, m, cv2.TM_CCOEFF_NORMED).max()), 4)
    from words import words
    W_ = [[round(sum(F.width(t) for t, _ in w_), 4) for w_ in words(l)] for l in lines]; B_ = [[any(b for _, b in w_) for w_ in words(l)] for l in lines]
    wid = [round((sum(F.width(t) for x in l for t, _ in x) + F.advance(" ") * (len(l) - 1)) * em / w, 3) for l in L]
    nxt = [round((F.width("".join(t for t, _ in L[i + 1][0])) + F.advance(" ")) * em / w + wid[i], 3) if i + 1 < len(L) else None for i in range(len(L))]
    rows.append([num, c["name"], c["type"], bool(c.get("races")), bool(c.get("spellSchool")), fixed, round(v, 3), n, dx, dy, wid, nxt, round(em * LINE * T["lines"] * len(L) / h, 3), len("".join(t for l in lines for t, _ in l)), W, W_, key, tune, round(F.advance(" "), 4), [round(T["width"] * k / (T["size"] * k), 3), round(T["height"] / T["size"], 3), T.get("cut")], B_, [len(x) for l in lines for x in words(l) for x in ["".join(t for t, _ in x)]]])
import lzma
b = base64.b64encode(lzma.compress(json.dumps(rows).encode())).decode(); print("BLOB-BEGIN rows")
for i in range(0, len(b), 4000): print(b[i:i + 4000])
print("BLOB-END"); print("COUNT", count, "median fit", np.median([r[6] for r in rows]))
