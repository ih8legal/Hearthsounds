"""Scratch: which cards have a paint whose see-through is only up to its color."""
import json, collections
from game_files import Game
from diamond_models import read_models
if __name__ == "__main__":
    game = Game(); found = read_models(game)
    by = collections.defaultdict(list)
    for card, n in found["cards"].items(): by[n].append(card)
    print("MODELS", len(found["models"]), "CARDS", len(found["cards"]), "BYTES", len(json.dumps(found)))
    for n, model in enumerate(found["models"]):
        for k, t in enumerate(model["things"]):
            p = t["paint"]
            if not p.get("even"): continue
            c = p.get("color", [1, 1, 1, 1]); rows = c if isinstance(c[0], list) else [[0, *c]]
            a = [r[4] for r in rows]
            print("EVEN", by[n][0], "thing", k, "blend", t.get("blend"), "alpha from", round(min(a), 3), "to", round(max(a), 3), "steps", len(rows), "flat" if t.get("flat") else "")
