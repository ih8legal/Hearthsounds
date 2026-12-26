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
    game = Game(); reader = Reader(game); parts = Parts(game, reader); g = Gatherer(parts)
    thing = parts.numbered(PREFABS["MINION"]["diamond"]); tree = g.tree(thing, NOWHERE)
    tree["below"] = [n for n in tree["below"] if n["name"] == "RootObject"]
    things = [(node, at, only, drawn) for node, at, only, drawn in walk(tree, purposes(tree)[0])]
    plane = next((node, at) for node, at, *_ in things if node["name"] == "PortraitFrame_RTT_mesh")
    collectible = read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: c for c, n in parts.cards.items() if c in collectible}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    own = {"usual": plane[0]["mesh"]}
    for card, path in sorted(found.items()):
        root = parts.numbered(number(path), "GameObject"); mesh = root and next((n.mesh for n in Scene(parts, root).nodes if n.mesh), None)
        if mesh: own[card] = mesh
    spots = {"left": (230, 552), "gem": (297, 545), "right": (370, 552), "banner": (300, 510), "low": (300, 580), "side": (40, 400), "opening": (300, 300)}
    for name, (px, py) in spots.items():
        x, z = spot(px, py); rows = []
        for node, at, only, drawn in things:
            if not node["mesh"] or node["mesh"] == "quad" or not drawn or "RTT" in node["name"]: continue
            p, uv, ix, _ = triangles(parts, node["mesh"]); h = height(p, ix, at, x, z)
            if h is not None: rows.append((round(h, 4), node["name"], list(only)))
        print("SPOT", name, round(x, 3), round(z, 3), "frame", sorted(rows, reverse=True)[:6])
        print("PLANES", name, {c: (lambda h: None if h is None else round(h, 4))(height(*(lambda t: (t[0], t[2]))(triangles(parts, m)), plane[1], x, z)) for c, m in own.items()})
    for c in ("usual", "DMF_188"):
        p, uv, ix, t = triangles(parts, own[c]); m = plane[1]
        rows = sorted({(round(m[8] * a[0] + m[9] * a[1] + m[10] * a[2] + m[11], 3), round(m[0] * a[0] + m[1] * a[1] + m[2] * a[2] + m[3], 3), round(m[4] * a[0] + m[5] * a[1] + m[6] * a[2] + m[7], 3), round(u[0], 3), round(u[1], 3)) for a, u in zip(p, uv)})
        print("MESH", c, t["m_Name"], "(up, right, height, u, v)", rows[:40])
