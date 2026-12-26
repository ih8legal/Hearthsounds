"""Scratch: which cards have a second texture that both pushes and says what dissolves."""
import collections
from game_files import Game
from diamond_models import read_models
if __name__ == "__main__":
    found = read_models(Game()); by = collections.defaultdict(list)
    for card, n in found["cards"].items(): by[n].append(card)
    seen = collections.Counter()
    for n, model in enumerate(found["models"]):
        for k, t in enumerate(model["things"]):
            p = t["paint"]; w = p.get("with")
            if not w: continue
            kind = ("pushes" if "by" in w else "adds" if w.get("adds") else "multiplies", "with color" if "color" in w else "no color", "dissolves with it" if p.get("dissolvesWithSecond") else "")
            seen[kind] += 1
            if "color" not in w and p.get("dissolvesWithSecond"): print("BOTH", by[n], k)
    print("SEEN", dict(seen))
