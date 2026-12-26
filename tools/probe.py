"""Scratch: what is above what around the lower edge of a scene."""
import struct
from game_files import Game, check, unpack
from game_parts import Parts, Lists, UV
from game_sounds import Reader
from game_frames import PREFABS, Gatherer
from card_frames import NOWHERE, purposes, walk
from card_links import number, read_tables
from diamond_models import Scene, column
from unity_file import UnityFile
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel") and tree.get("m_DiamondPlaneRTT_Hand"): out[n] = tree["m_DiamondPlaneRTT_Hand"]
    return out

def about2(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = tree["m_DiamondModel"], tree.get("m_DiamondPlaneRTT_Hand")
    return out

LEFT, BOTTOM, WIDE = -1.2, -1.61, 2.42; HIGH = WIDE / 0.714
def spot(px, py): return LEFT + px / 600 * WIDE, BOTTOM + (1 - py / 840) * HIGH

def triangles(parts, mesh):
    tree = parts.tree(mesh); apart = tree["m_StreamData"]
    points = parts.apart(mesh, apart) if apart["path"] else bytes(tree["m_VertexData"]["m_DataSize"])
    at = list(zip(*(column(tree, points, 0, k) for k in range(3))))
    lay = Lists.layout(tree); uv = list(zip(column(tree, points, UV, 0), column(tree, points, UV, 1))) if UV in lay else [(0, 0)] * len(at)
    wide = tree["m_IndexFormat"]; raw = bytes(tree["m_IndexBuffer"]); ix = struct.unpack(f"<{len(raw) // (4 if wide else 2)}{'I' if wide else 'H'}", raw)
    return at, uv, ix, tree

def height(at, ix, m, x, z):
    """The highest place of a mesh there."""
    best = None
    moved = [(sum(m[k] * p[k] for k in range(3)) + m[3], sum(m[4 + k] * p[k] for k in range(3)) + m[7], sum(m[8 + k] * p[k] for k in range(3)) + m[11]) for p in at]
    for i in range(0, len(ix), 3):
        a, b, c = (moved[j] for j in ix[i:i + 3])
        d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
        if abs(d) < 1e-12: continue
        u = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / d; v = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / d; w = 1 - u - v
        if min(u, v, w) < -1e-6: continue
        h = u * a[1] + v * b[1] + w * c[1]
        if best is None or h > best: best = h
    return best

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    thing = parts.numbered(PREFABS["MINION"]["diamond"]); g = Gatherer(parts); tree = g.tree(thing, NOWHERE)
    tree["below"] = [n for n in tree["below"] if n["name"] == "RootObject"]
    plane = next((node, at) for node, at, *_ in walk(tree, purposes(tree)[0]) if node["name"] == "PortraitFrame_RTT_mesh")
    collectible = read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: c for c, n in parts.cards.items() if c in collectible}
    def models(job):
        return None
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about2): found |= {cards[n]: v for n, v in more.items()}
    # A spot on the card -> the place in the scene, by the usual mesh's texture places: u = (x - left) / 2.575 ...
    for card in ("DMF_188", "AV_143", "BE_004", "TSC_908", "JAIL_721", "TTN_429", "REV_934", "BE_557", "TIME_609"):
        if card not in found: continue
        model, own = found[card]
        scene = Scene(parts, parts.numbered(number(model), "GameObject"))
        for i, node in enumerate(scene.nodes):
            if not node.mesh or "Mask" not in node.name: continue
            p, uv, ix, t = triangles(parts, node.mesh); m = scene.at(i, 0)
            line = {}
            for v in (0.005, 0.03, 0.05, 0.08, 0.10, 0.12, 0.15, 0.2, 0.3):
                x, z = -0.005 + (0.5 - 0.5) * 2.575, 0.11 + (v - 0.5) * 2.575
                line[v] = [None if (h := height(p, ix, m, x + dx, z)) is None else round(h, 3) for dx in (-1.0, -0.6, -0.4, -0.2, 0, 0.2, 0.4, 0.6, 1.0)]
            print("MASK", card, i, node.name, t["m_Name"], "own plane" if own else "usual plane", line)
