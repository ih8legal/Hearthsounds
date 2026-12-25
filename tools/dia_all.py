"""Scratch: every card's diamond fields, kept in the cache."""
import json, os
from game_files import check, unpack
from unity_file import UnityFile
from card_links import read_tables, number
def diamond_in(job):
    file, stored, numbers, unity = job; things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = {k: v for k, v in tree.items() if "iamond" in k and v and v != {"m_FileID": 0, "m_PathID": 0}}
    return out
def every(D):
    at = "/tmp/cache/diamonds.json"
    if os.path.exists(at): return json.load(open(at))
    collectible = read_tables(D.reader.one("dbf.unity3d")).collectible; cards = {n: c for c, n in D.parts.cards.items() if c in collectible}; found = {}
    for _, defs in D.reader.many("Card definitions", set(cards), D.parts._where, diamond_in): found |= {cards[n]: {**d, "guid": number(d["m_DiamondModel"])} for n, d in defs.items()}
    json.dump(found, open(at, "w")); return found
