"""Scratch: names of the game's parts, and which golden pictures Blizzard's card library has."""
import base64, collections, json, lzma, re, time, urllib.request
from game_files import Game
from game_sounds import Reader
UA = "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"
def blob(name, text):
    b = base64.b64encode(lzma.compress(text.encode())).decode(); print("BLOB-BEGIN", name)
    for i in range(0, len(b), 4000): print(b[i:i + 4000])
    print("BLOB-END", flush=True)
def page(q):
    r = urllib.request.Request("https://hearthstone.blizzard.com/en-us/api/cards?" + q, headers={"User-Agent": UA})
    return json.loads(urllib.request.urlopen(r, timeout=60).read())
one = page("locale=en_US&page=1&pageSize=5")
print("KEYS", {k: (len(v) if isinstance(v, list) else v) for k, v in one.items()}); print("CARD", json.dumps(one["cards"][0])[:1500])
rows, n = [], 1
while True:
    p = page(f"locale=en_US&page={n}&pageSize=200&gameMode=constructed&sort=manaCost&order=asc")
    for c in p["cards"]:
        g, i = c.get("imageGold"), c.get("image")
        rows.append([c["id"], c.get("slug"), (g.get("en_US") if isinstance(g, dict) else g) or "", (i.get("en_US") if isinstance(i, dict) else i) or "", c.get("cardSetId"), c.get("classId"), c.get("multiClassIds"), c.get("cardTypeId"), c.get("rarityId")])
    if n >= p.get("pageCount", 0) or not p["cards"]: break
    n += 1; time.sleep(0.5)
print("SITE", len(rows), "with golden", sum(bool(r[2]) for r in rows), collections.Counter(r[4] for r in rows if r[2]).most_common(12))
blob("site", json.dumps(rows))
game = Game(); reader = Reader(game)
refs = set()
for n in reader.names:
    if n.lower().endswith(".dll") and ("Assembly" in n or "Blizzard" in n or "Hearthstone" in n):
        data = game.read(reader.names[n])
        for m in re.finditer(rb"(?:[\x20-\x7e]\x00){3,120}\.\x00(?:[a-zA-Z0-9]\x00){2,8}:\x00(?:[0-9a-f]\x00){32}", data): refs.add(m.group().decode("utf-16-le"))
print("REFS", len(refs)); blob("refs", "\n".join(sorted(refs)))
