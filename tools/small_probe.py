"""Scratch: what the two smaller cards are, and whether their art can be had."""
import json, urllib.request, collections, concurrent.futures
def get(url, method="GET"):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, method=method, headers={"User-Agent": "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"}), timeout=40); return r.status, r.read() if method == "GET" else r.headers.get("content-length")
    except urllib.error.HTTPError as e: return e.code, b""
    except Exception as e: return repr(e)[:80], b""
def main():
    s, raw = get("https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"); cards = json.loads(raw); by = {c["id"]: c for c in cards}; print("CARDS", len(cards))
    for c in cards:
        if c.get("name") in ("Noxious Cadaver", "Bonedigger Geist", "Plagued Grain", "Runeforging", "Chained Guardian", "Reska, the Pit Boss"): print("CARD", {k: v for k, v in c.items() if k not in ("flavor", "artist")})
    art = "https://art.hearthstonejson.com/v1/512x/{}.webp"
    for c in cards:
        if c.get("name") in ("Noxious Cadaver", "Bonedigger Geist", "Plagued Grain", "Runeforging"):
            for u in (art, "https://art.hearthstonejson.com/v1/render/latest/enUS/512x/{}.png"): print("ART", c["name"], u.format(c["id"]), get(u.format(c["id"]), "HEAD"))
    with concurrent.futures.ThreadPoolExecutor(24) as pool: found = list(pool.map(lambda c: (c["id"], c.get("name"), c.get("set"), get(art.format(c["id"]), "HEAD")[0]), cards))
    print("STATUS", collections.Counter(str(f[3]) for f in found)); print("MISSING", [f for f in found if f[3] != 200][:80])
