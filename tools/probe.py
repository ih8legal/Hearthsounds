"""Scratch: everything in the scenes of some diamond cards, and what their definitions say about diamond cards."""
import json
from game_files import Game, check, unpack
from game_parts import Lists, Parts
from game_sounds import Reader
from diamond_models import Models, Scene, moments
from card_links import number
import card_links
from unity_file import UnityFile
CARDS = ("REV_022", "CATA_470")
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = tree
    return out

def short(v):
    if isinstance(v, dict) and set(v) <= {"x", "y", "z", "w"}: return [round(x, 3) for x in v.values()]
    if isinstance(v, dict): return {k: short(x) for k, x in v.items()}
    return round(v, 3) if isinstance(v, float) else v

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    collectible = card_links.read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: card for card, n in parts.cards.items() if card in CARDS}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    makes = Models(parts, reader.unity)
    first = True
    for card in CARDS:
        tree = found.get(card)
        if not tree: print("NONE", card); continue
        if first: print("ALLFIELDS", sorted(tree)); first = False
        print("DEF", card, json.dumps({k: short(v) for k, v in tree.items() if v not in (None, "", 0, [], {}) and any(w in k for w in ("Diamond", "Portrait", "Premium", "Golden", "RTT"))}))
        thing = parts.numbered(number(tree["m_DiamondModel"]), "GameObject")
        scene = Scene(parts, thing); file = parts.file(thing[0])
        length = scene.timeline.length or 10
        print("SCENE", card, "length", length, "nodes", len(scene.nodes))
        places = {}
        def walk(place, path, depth):
            t = file.tree(place); kinds = [file.kind(c["component"]["m_PathID"]) for c in t["m_Component"]]
            i = len(places); places[i] = place
            n = scene.nodes[i]
            line = f"{'  ' * depth}{i} {t['m_Name']} active {t['m_IsActive']} layer {t['m_Layer']} at {[[round(x, 3) for x in a] for a in n.at] if n.at else None} {[k for k in kinds if k not in ('Transform', 'MeshFilter')]}"
            if n.mesh:
                m = parts.tree(n.mesh); line += f" MESH {m['m_Name']} points {m['m_VertexData']['m_VertexCount']} pieces {[s['indexCount'] for s in m['m_SubMeshes']]} drawn {n.drawn} order {n.order} shows {[scene.shows(i, x) for x in (0, 0.5, 2, 5)]}"
            print("NODE", line[:900], "PLACES", [[round(q, 3) for q in scene.at(i, x)] for x in (0, 1, 3, 6)] if n.mesh else "")
            for piece, key in enumerate(n.materials):
                if not key: print("NODE", "  " * depth, "   material", piece, None); continue
                m = makes.materials[key]
                print("NODE", "  " * depth, "   material", piece, m["tree"]["m_Name"], "|", m["shader"], "| queue", m["queue"], "blend", m["blend"], "tex", {s: (parts.tree(x[0]).get("m_Name"), x[1], x[2]) for s, x in m["textures"].items()}, "color", {k: [round(q, 3) for q in v] for k, v in list(m["colors"].items())}, "floats", {k: round(v, 3) for k, v in m["floats"].items()}, "keywords", sorted(m["keywords"]), "changes", {x: scene.material(i, piece, m, x) for x in (0, 1, 3, 6)})
            for c in t["m_Component"]:
                c = c["component"]["m_PathID"]
                if file.kind(c) == "MonoBehaviour":
                    print("NODE", "  " * depth, "   script", json.dumps(short({k: v for k, v in file.tree(c).items() if k not in ("m_GameObject", "m_Name")}), default=str)[:420])
            transform = next(c["component"]["m_PathID"] for c in t["m_Component"] if file.kind(c["component"]["m_PathID"]) in ("Transform", "RectTransform"))
            for child in file.tree(transform)["m_Children"]: walk(file.owner(child["m_PathID"]), path + "/" + t["m_Name"], depth + 1)
        walk(thing[1], "", 0)
