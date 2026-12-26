"""Scratch: may a web page read these files?"""
import urllib.request, urllib.error
from game_files import Game
def ask(url, method="GET", **more):
    h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/143 Safari/537.36", "Origin": "https://ih8legal.github.io", "Referer": "https://ih8legal.github.io/", **more}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h, method=method), timeout=30) as r: code, got = r.status, r.headers
    except urllib.error.HTTPError as e: code, got = e.code, e.headers
    except Exception as e: print("  ", method, url[:90], "FAILED", e); return
    print("  ", method, code, url[:100]); print("      ", {k.lower(): v for k, v in got.items() if k.lower().startswith(("access-", "server", "cross-", "content-r", "content-type", "accept-r", "cache-c", "age", "via", "x-cache"))})
if __name__ == "__main__":
    g = Game().open("Windows", "enUS")
    print("SERVERS", g.servers)
    print("ROW", g._row("/cdns"))
    f = next(f for f in g.files if f[0].endswith(".unity3d")); key, start, size = g.where(f)
    place = f"{key[:2]}/{key[2:4]}/{key}"
    for s in g.servers:
        ask(s + place, Range=f"bytes={start}-{start+99}")
        ask(s + place, "OPTIONS", **{"Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "range"})
    for u in ("https://art.hearthstonejson.com/v1/512x/EX1_298.webp", "https://art.hearthstonejson.com/v1/render/latest/enUS/512x/EX1_298.png", "https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json",
              "https://raw.githubusercontent.com/ih8legal/Hearthsounds/card-list/index-5.json.gz"): ask(u, Range="bytes=0-99")
