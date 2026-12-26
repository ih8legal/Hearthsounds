"""Scratch: Jandice's glows."""
import json
from game_files import Game, check, unpack
from game_parts import Parts
from game_sounds import Reader
from diamond_models import Models, Scene, setting
from card_links import number
from unity_file import UnityFile
NAMES = ("setesh", "ravitz")
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = {"model": tree["m_DiamondModel"], "plane": tree.get("m_DiamondPlaneRTT_Hand"), "wall": tree.get("m_DiamondBackground_Hand"), "backdrop": tree.get("m_DiamondPortraitTexturePath"), "clear": tree["m_DiamondPlaneRTT_CearColor"], "more": {k: v for k, v in tree.items() if "iamond" in k}}
    return out

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    cards = {n: c for c, n in parts.cards.items() if c.startswith("BE_")}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    for card in [c for c, v in found.items() if any(n in v["model"].lower() for n in NAMES)]:
        print("DEFINITION", card, json.dumps(found[card]["more"], default=str))
        thing = parts.numbered(number(found[card]["model"]), "GameObject")
        models = Models(parts, reader.unity); model = models.model(thing, found[card]); scene = Scene(parts, thing)
        print("MODEL", {k: v for k, v in model.items() if k != "things"})
        for k, t in enumerate(model["things"]):
            t = json.loads(json.dumps(t)); 
            if isinstance(t["at"][0], list): t["at"] = t["at"][:2] + ["..."]
            def cut(x):
                if isinstance(x, dict): return {a: cut(b) for a, b in x.items()}
                if isinstance(x, list) and x and isinstance(x[0], list) and len(x) > 3: return x[:2] + ["...", x[len(x) // 4], x[-1]]
                return x
            print("THING", k, json.dumps(cut(t)))
        for i, node in enumerate(scene.nodes):
            print("NODE", i, node.name, "above", node.above, "on", scene._is_on(node), "drawn", node.drawn, "order", node.order, "mesh", bool(node.mesh), "recording", bool(node.recording), "place", [round(n, 3) for n in scene.at(i, 0)])
        for thing_, mods in scene.timeline.modifiers.items():
            for q in mods: print("CHANGES", thing_, scene.nodes[thing_].name, "piece", q.piece, q.name, "from", round(q.clip.begins, 2), "for", round(q.clip.length, 2), [q.at(q.clip.begins + q.clip.length * k / 6) for k in range(6)])
        for i, node in enumerate(scene.nodes):
            for m in node.materials:
                if not m: continue
                q = models.materials[m]
                box = parts.tree(node.mesh)["m_LocalAABB"]
                print("MATERIAL", i, node.name, parts.tree(m)["m_Name"], q["shader"], "queue", q["queue"], "blend", [setting(q, s) for s in q["blend"]], "keywords", sorted(q["keywords"]), "floats", {k: round(v, 3) for k, v in q["floats"].items()}, "colors", {k: [round(x, 3) for x in v] for k, v in q["colors"].items()}, "textures", {k: (parts.tree(v[0])["m_Name"], v[1], v[2]) for k, v in q["textures"].items()}, "box", box)
