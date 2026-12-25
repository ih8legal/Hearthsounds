"""Scratch: which versions of a card's art are there, and where?"""
import collections, json, re, sys, traceback, urllib.request
from card_links import number, read_manifest, read_tables
from game_files import Game, check, unpack
from game_sounds import Reader
from unity_file import UnityFile

WORDS = re.compile("portrait|premium|golden|diamond|signature|texture|material|frame|quality", re.I)


def versions_in(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        place = things.inside.get(n)
        if not place:
            continue
        for tree in things.parts(place):
            if "m_PlayEffectDef" in tree:
                out[n] = {k: v for k, v in tree.items() if WORDS.search(k)}
                out[n]["_all"] = sorted(tree)
    return out


def head(url):
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"})
        with urllib.request.urlopen(request, timeout=30) as r:
            data = r.read()
            return f"{r.status} {r.headers.get('Content-Type')} {len(data)}"
    except Exception as e:
        return f"{type(e).__name__} {getattr(e, 'code', '')}"


def main():
    base = "https://art.hearthstonejson.com/v1/"
    for card in ("EX1_298", "BE_012", "BE_005"):
        for form in ("render/latest/enUS/512x/{}.png", "render/latest/enUS/512x/{}_premium.png", "render/latest/enUS/512x/{}_golden.png",
                     "render/latest/enUS/512x/{}_signature.png", "render/latest/enUS/512x/{}_diamond.png", "render/latest/enUS/256x/{}.png",
                     "512x/{}.webp", "512x/{}_premium.webp", "512x/{}_signature.webp", "512x/{}_diamond.webp", "orig/{}.png", "orig/{}_premium.png",
                     "orig/{}_signature.png", "orig/{}_diamond.png", "premium/512x/{}.webp", "signature/512x/{}.webp", "signature/{}.png", "diamond/512x/{}.webp"):
            print("URL", form.format(card), head(base + form.format(card)), flush=True)

    reader = Reader(Game())
    cards, where = read_manifest(reader.one("asset_manifest.unity3d"))
    tables = read_tables(reader.one("dbf.unity3d"))
    cards = {card: n for card, n in cards.items() if card in tables.collectible}
    found = {}
    for _, part in reader.many("Card definitions", set(cards.values()), where, versions_in):
        found |= part
    names = {n: card for card, n in cards.items()}
    first = next(iter(found.values()))
    print("ALL FIELDS", first["_all"])
    counts = collections.Counter()
    for n, tree in found.items():
        for k, v in tree.items():
            if k != "_all" and v not in ("", None, [], 0, {}):
                counts[k] += 1
    print("DEFINITIONS", len(found))
    for k, c in counts.most_common():
        print("COUNT", k, c)
    for card in ("EX1_298", "BE_012", "BE_005", "CS2_029", "AV_100"):
        tree = found.get(cards.get(card))
        print("CARD", card, tables.names.get(card), json.dumps({k: v for k, v in (tree or {}).items() if k != "_all" and v}, default=str))
        for k, v in (tree or {}).items():
            if isinstance(v, str) and number(v):
                print("   ", k, "->", where.get(number(v)))
    json.dump({names[n]: {k: v for k, v in t.items() if k != "_all" and v} for n, t in found.items()}, open("versions.json", "w"), default=str)


main()
