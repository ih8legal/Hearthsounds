import collections, gzip, json, random, re, urllib.request
UA = "Hearthsounds-dev/0.1 (+https://github.com/ih8legal/Hearthsounds)"
def get(url):
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"}), timeout=120).read()
    return gzip.decompress(r) if r[:2] == b"\x1f\x8b" else r
def head(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA}), timeout=30) as r: return r.status
    except urllib.error.HTTPError as e: return e.code
    except Exception as e: return str(e)[:20]
hs = json.loads(get("https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"))
fs = {c["id"]: c for c in json.loads(get("https://static.firestoneapp.com/data/cards/cards_enUS.gz.json"))}
m = collections.defaultdict(collections.Counter)
for c in hs: m[(c["set"], bool(c.get("isMiniSet")))][fs[c["id"]]["set"]] += 1
print("SETMAP", {f"{k[0]}{'*' if k[1] else ''}": dict(v) for k, v in m.items()})
def norm(g):
    g = re.sub(r"\d+", "#", g)
    g = re.sub(r"^GAMEPLAY_EMOTE_HERO_#[A-Z]*_", "GE:", g, flags=re.I)
    g = re.sub(r"^VO_.*?(Male|Female|Male_Female|Neutral)_[A-Za-z]+_", "VO:", g, flags=re.I)
    return g
heroes = [c for c in fs.values() if c.get("collectible") and c.get("type") == "Hero"]
k = collections.Counter(norm(g) for c in heroes for g in (c.get("audio2") or {}))
print("HEROKEYS", len(k), k.most_common(170))
k = collections.Counter(norm(g) for c in fs.values() if c.get("collectible") and c.get("type") != "Hero" for g in (c.get("audio2") or {}))
print("CARDKEYS", len(k), k.most_common(60))
def show(i):
    a = fs[i].get("audio2") or {}
    print("CARD", i, fs[i]["name"], json.dumps({g: {e: (v.get("mainSounds"), [r["sound"] for r in v.get("randomSounds") or []]) for e, v in x.items()} for g, x in a.items()})[:3800])
mod = [c["id"] for c in heroes if c.get("audio2") and not any(g.startswith("GAMEPLAY") for g in c["audio2"])]
print("modern heroes", len(mod))
for i in mod[:2] + ["CATA_190h", "ICC_833", "GDB_310", "TIME_619"]:
    if i in fs: show(i)
rnd = [c for c in fs.values() if c.get("collectible") and any(e.get("randomSounds") for g in (c.get("audio2") or {}).values() for e in g.values())]
print("with random", len(rnd), [c["id"] for c in rnd[:10]])
for c in rnd[:2]: show(c["id"])
sp = [c["id"] for c in fs.values() if c.get("collectible") and c.get("type") == "Spell" and c.get("audio2")]
print("spells with audio", len(sp)); [show(i) for i in sp[:3]]
random.seed(4)
files = sorted({s for c in fs.values() if c.get("collectible") for g in (c.get("audio2") or {}).values() for e in g.values() for s in e.get("mainSounds") or []})
print("unique files", len(files), "VO", sum(f.upper().startswith("VO") for f in files))
for f in random.sample([f for f in files if f.upper().startswith("VO")], 16) + random.sample([f for f in files if not f.upper().startswith("VO")], 16):
    print("FILE", f, head("https://static.firestoneapp.com/audio/sounds/enUS/" + urllib.request.quote(f)), head("https://static.firestoneapp.com/audio/sounds/common/" + urllib.request.quote(f)))
