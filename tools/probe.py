import collections, gzip, json, sys, urllib.request

UA = "Hearthsounds-dev/0.1 (+https://github.com/ih8legal/Hearthsounds)"


def get(url, limit=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read(limit) if limit else r.read()
            enc = r.headers.get("Content-Encoding")
            print(f"GET {url}\n  {r.status} type={r.headers.get('Content-Type')} enc={enc} wire={len(raw)} final={r.url} lm={r.headers.get('Last-Modified')} cors={r.headers.get('Access-Control-Allow-Origin')}")
            if raw[:2] == b"\x1f\x8b" and not limit:
                raw = gzip.decompress(raw)
            return raw
    except Exception as e:
        print(f"GET {url}\n  FAILED {e}")
        return None


def cut(o, n=900):
    s = json.dumps(o, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "…"


hs = get("https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json")
if hs:
    cards = json.loads(hs)
    print("HSJSON collectible", len(cards), "bytes", len(hs))
    print("keys", collections.Counter(k for c in cards for k in c).most_common(60))
    print("sets", collections.Counter(c.get("set") for c in cards).most_common())
    print("types", collections.Counter(c.get("type") for c in cards).most_common())
    print("classes", collections.Counter(c.get("cardClass") for c in cards).most_common())
    print("rarity", collections.Counter(c.get("rarity") for c in cards).most_common())
    print("multi", cut([c for c in cards if c.get("classes")][:2]))
    for i in ("BE_732", "EX1_116", "HERO_01"):
        print(i, cut(next((c for c in cards if c["id"] == i), None), 1500))
    print("cost>10", [(c["id"], c["cost"]) for c in cards if c.get("cost", 0) > 10][:12])

fs = get("https://static.firestoneapp.com/data/cards/cards_enUS.gz.json") or get("https://static.zerotoheroes.com/data/cards/cards_enUS.gz.json")
if fs:
    data = json.loads(fs)
    data = data if isinstance(data, list) else list(data.values())
    print("FIRESTONE", len(data), "bytes", len(fs))
    coll = [c for c in data if c.get("collectible")]
    print("collectible", len(coll), "with audio2", sum(1 for c in coll if c.get("audio2")), "with audio", sum(1 for c in coll if c.get("audio")))
    by = {c["id"]: c for c in data}
    print("keys", collections.Counter(k for c in coll for k in c).most_common(60))
    for i in ("BE_732", "EX1_116", "HERO_01", "BE_204"):
        c = by.get(i)
        if c:
            print(i, "audio2", cut(c.get("audio2"), 3500))
            print(i, "rest", cut({k: v for k, v in c.items() if k not in ("audio", "audio2")}, 1200))
    groups = collections.Counter()
    effects = collections.Counter()
    for c in coll:
        for g, effs in (c.get("audio2") or {}).items():
            groups[g if len(g) < 26 else g[:12] + "…"] += 1
            for e in effs:
                effects[e] += 1
    print("groups", groups.most_common(70))
    print("effects", effects.most_common(40))
    miss = collections.Counter(c.get("set") for c in coll if not c.get("audio2"))
    print("no audio by set", miss.most_common(60))
    print("no audio by type", collections.Counter(c.get("type") for c in coll if not c.get("audio2")).most_common())
    ext = collections.Counter(s.rsplit(".", 1)[-1] for c in coll for g in (c.get("audio2") or {}).values() for e in g.values() for s in (e.get("mainSounds") or []))
    print("ext", ext)
    if hs:
        a = {c["id"] for c in cards}
        b = {c["id"] for c in coll}
        print("in HSJSON not FS", len(a - b), sorted(a - b)[:20], "in FS not HSJSON", len(b - a), sorted(b - a)[:20])

for u in (
    "https://static.firestoneapp.com/audio/sounds/enUS/VO_BE_732_Male_StoneGiant_Play_01.ogg",
    "https://static.firestoneapp.com/audio/sounds/common/BE_732_KronnTheImpaler_Stinger.ogg",
    "https://art.hearthstonejson.com/v1/512x/BE_732.webp",
    "https://art.hearthstonejson.com/v1/512x/HERO_01.webp",
    "https://art.hearthstonejson.com/v1/orig/EX1_116.png",
):
    get(u)
