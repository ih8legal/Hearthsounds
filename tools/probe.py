"""Scratch: how large minions land, and which textures the game's boards have."""
import collections, json, re, sys, traceback
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
from card_links import number
from look_in import Looker
if __name__ == '__main__':
    game = Game(); reader = Reader(game); parts = Parts(game, reader); look = Looker(parts)
    for title, ref in (("ALLY LARGE", "513cb0dd369e94392a07ca635673e08d"), ("ALLY MEDIUM", "b66403dbb17e349b7a74ccac69286f92"), ("ALLY SMALL", "786da6b44c25c46d39459e873d237292")):
        print("=== ", title); look.show(parts.numbered(ref, "GameObject"))
    dbf = reader.one("dbf.unity3d")
    names = [t["m_Name"] for t in dbf.scripts()]; print("TABLES", names)
    for t in dbf.scripts({"BOARD"}):
        rows = next(r for r in t.values() if isinstance(r, list)); print("BOARDS", len(rows), json.dumps(rows[-3:], default=str)[:1500])
        for r in rows: print("BOARD", r.get("m_ID"), r.get("m_noteDesc"), {k: v for k, v in r.items() if isinstance(v, str) and ":" in v})
