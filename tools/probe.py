"""Scratch: with what color the game clears each scene's picture."""
import json
from game_files import Game, check, unpack
from game_parts import Parts
from game_sounds import Reader
from unity_file import UnityFile
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = tree["m_DiamondPlaneRTT_CearColor"], tree.get("m_DiamondPlaneRTT_Hand")
    return out

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    cards = {n: c for c, n in parts.cards.items()}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    for card, (c, plane) in sorted(found.items()): print("CLEAR", card, [round(c[k] * 255) for k in "rgb"], "alpha", round(c["a"], 3), "own plane" if plane else "")
