"""Scratch: where whole cards could come from."""
import base64, collections, concurrent.futures, io, json, random, sys, urllib.request
from PIL import Image
UA = "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"
def get(url, method="GET", headers={}):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, **headers}, method=method), timeout=40)
        return r.status, dict(r.headers), r.read() if method == "GET" else b""
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()[:500]
    except Exception as e: return str(e)[:100], {}, b""
def shot(name, image, quality=82):
    d = io.BytesIO(); image.convert("RGB").save(d, "JPEG", quality=quality); t = base64.b64encode(d.getvalue()).decode()
    print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)

cards = json.loads(get("https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json")[2])
print("collectible", len(cards))
random.seed(1)
groups = collections.defaultdict(list)
for c in cards: groups[c.get("set")].append(c)
pick = []
for s, cs in groups.items(): pick += [(s, c) for c in random.sample(cs, min(len(cs), 8 if s != "BE" else 40))]
def check(item):
    s, c = item
    return s, c, {w: get(f"https://art.hearthstonejson.com/v1/render/latest/enUS/{w}x/{c['id']}.png", "HEAD") for w in (256, 512)}
with concurrent.futures.ThreadPoolExecutor(6) as pool: found = list(pool.map(check, pick))
by = collections.defaultdict(collections.Counter); sizes = {256: [], 512: []}
for s, c, r in found:
    for w, (code, h, _) in r.items():
        by[s][w, code] += 1
        if code == 200: sizes[w].append(int(h.get("Content-Length", 0)))
for s, n in by.items(): print("RENDER", s, dict(n))
for w, v in sizes.items(): v.sort(); print("SIZE", w, len(v), v and [v[len(v) * q // 100] for q in (5, 50, 95)])
print("HEADERS", found[0][2][256][1])
ids = "EX1_573 BE_012 CS2_029 CS2_106 ICC_828 TOY_524 RLK_086 EDR_812 LEG_RLK_706 HERO_02ba BE_001 REV_990".split()
row = []
for i in ids:
    code, h, data = get(f"https://art.hearthstonejson.com/v1/render/latest/enUS/256x/{i}.png")
    print("PIC", i, code, len(data))
    if code == 200:
        im = Image.open(io.BytesIO(data)).convert("RGBA"); bg = Image.new("RGBA", im.size, (246, 230, 196, 255)); bg.alpha_composite(im); row.append(bg.resize((256, 256 * im.height // im.width)))
if row:
    H = max(r.height for r in row); sheet = Image.new("RGB", (256 * 6, H * ((len(row) + 5) // 6)), (246, 230, 196))
    for k, r in enumerate(row): sheet.paste(r.convert("RGB"), (k % 6 * 256, k // 6 * H))
    shot("renders", sheet)
# what the official site says
for url in ("https://hearthstone.blizzard.com/en-us/cards", "https://hearthstone.blizzard.com/en-us/cards/68-cenarius", "https://us.api.blizzard.com/hearthstone/cards?locale=en_US", "https://hearthstone.blizzard.com/en-us/api/cards"):
    code, h, data = get(url, headers={"Accept": "text/html"})
    text = data.decode(errors="ignore")
    print("SITE", url, code, len(text), h.get("Content-Type"), "gold" in text.lower(), "cloudfront" in text)
    for word in ("imageGold", "cloudfront.net", "diamond", "signature"):
        at = text.find(word)
        if at >= 0: print("   ", word, "...", text[max(0, at - 200):at + 300].replace("\n", " "))
