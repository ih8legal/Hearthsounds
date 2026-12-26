"""Scratch: what the game has for playing each card."""
import collections, json
from card_links import read_tables, number
from game_files import Game, check, unpack
from unity_file import UnityFile
from game_parts import Parts
from game_sounds import Reader

def found_in(job):
    """{number of a card's definition: its fields that aren't empty and look like something that is shown or played}."""
    entry, stored, wanted, unity = job
    file = UnityFile(check(entry, unpack(stored)), unity); out = {}
    for n in wanted:
        place = file.inside.get(n)
        if not place: continue
        for tree in file.parts(place):
            if "m_PortraitTexturePath" not in tree and "m_PlayEffectDef" not in tree: continue
            got = {}
            def walk(v, path):
                if isinstance(v, dict):
                    for k, x in v.items(): walk(x, f"{path}.{k}" if path else k)
                elif isinstance(v, list):
                    for i, x in enumerate(v[:12]): walk(x, f"{path}[]")
                elif isinstance(v, str) and v and ("prefab" in v): got.setdefault(path, []).append(v)
            walk(tree, "")
            out[n] = {"uses": got, "keys": sorted(tree)}
    return out

def main():
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    file = reader.one("dbf.unity3d")
    tables = read_tables(file)
    tags = {t["m_Name"]: next(r for r in t.values() if isinstance(r, list)) for t in file.scripts({"CARD", "CARD_TAG", "BOARD"})}
    ids = {c["m_ID"]: c["m_noteMiniGuid"] for c in tags["CARD"]}
    kind = {ids[t["m_cardId"]]: t["m_tagValue"] for t in tags["CARD_TAG"] if t["m_tagId"] == 202 and t["m_cardId"] in ids}
    rarity = {ids[t["m_cardId"]]: t["m_tagValue"] for t in tags["CARD_TAG"] if t["m_tagId"] == 203 and t["m_cardId"] in ids}
    KIND = {3: "HERO", 4: "MINION", 5: "SPELL", 7: "WEAPON", 10: "HERO_POWER", 39: "LOCATION"}
    cards = {n: c for c, n in parts.cards.items() if c in tables.collectible}
    all_ = {}
    for _, definitions in reader.many("Card definitions", set(cards), parts.where, found_in):
        for n, d in definitions.items(): all_[cards[n]] = d
    print("CARDS", len(all_), collections.Counter(KIND.get(kind.get(c), kind.get(c)) for c in all_))
    print("KEYS", next(iter(all_.values()))["keys"])
    by = collections.defaultdict(lambda: collections.Counter()); example = {}
    for c, d in all_.items():
        for path in d["uses"]:
            by[path][KIND.get(kind.get(c), kind.get(c))] += 1; example.setdefault(path, (c, d["uses"][path][0]))
    for path, n in sorted(by.items(), key=lambda x: -sum(x[1].values())): print("FIELD", path, dict(n), example[path])
    json.dump({"cards": {c: d["uses"] for c, d in all_.items()}, "kind": kind, "rarity": rarity, "names": tables.names}, open("/tmp/plays.json", "w"))
    for path in by:
        if "Custom" in path or "Socket" in path:
            for c, d in sorted(all_.items()):
                if path in d["uses"]: print("CUSTOM", path, c, KIND.get(kind.get(c)), tables.names.get(c), "|", [u.split(":")[0] for u in d["uses"][path]])
    print("BOARDS", json.dumps([{k: v for k, v in b.items() if isinstance(v, (int, str))} for b in tags.get("BOARD", [])])[:6000])
