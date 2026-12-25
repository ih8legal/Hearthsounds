"""Scratch: which effects the game has for a minion that is played."""
import re
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
game = Game(); reader = Reader(game); parts = Parts(game, reader)
print("VERSION", game.version)
for title, ref in (("ALLY", "81be4c58f5a9d454e815f1b0703d8179"),):
    name, place = parts.numbered(ref, "GameObject"); file = parts.file(name)
    print("TABLE", title, name, file.tree(place)["m_Name"])
    for t in file.parts(place):
        for k, v in t.items():
            if isinstance(v, list) and v:
                print("LIST", k, len(v), str(v[0])[:300])
                for row in v:
                    text = str(row); m = re.search(r"([\w ]+)\.prefab:([0-9a-f]{32})", text)
                    print("ROW", re.sub(r":[0-9a-f]{32}", "", text)[:160], m and m[2])
