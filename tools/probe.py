"""Scratch: everything the background mesh of diamond cards has, and the shader's inputs by name."""
import base64, io, json
import numpy as np
from PIL import Image
from game_files import Game, check, unpack
from game_parts import Lists, Parts
from game_sounds import Reader
from game_frames import PREFABS
from diamond_models import Models, Scene
from card_links import number
import card_links

def about(job):
    from unity_file import UnityFile
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = {k: v for k, v in tree.items() if "Diamond" in k or k == "m_PortraitTexturePath"}
    return out

def show(im, name, quality=80):
    b = io.BytesIO(); im.convert("RGB").save(b, "JPEG", quality=quality); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END")

def channels(parts, thing):
    tree = parts.tree(thing); data = tree["m_VertexData"]; n = data["m_VertexCount"]; apart = tree["m_StreamData"]
    raw = parts.apart(thing, apart) if apart["path"] else bytes(data["m_DataSize"])
    print("MESH", tree["m_Name"], "points", n, "raw", len(raw), "CHANNELS", [(i, c["stream"], c["offset"], c["format"], c["dimension"]) for i, c in enumerate(data["m_Channels"]) if c["dimension"]])
    layout = Lists.layout(tree)
    for c, one in sorted(layout.items()):
        start, kind, each, *_ = one; many = data["m_Channels"][c]["dimension"] & 15
        form, size = {0: ("<f4", 4), 1: ("<f2", 2), 2: ("u1", 1), 3: ("i1", 1), 4: ("<u2", 2), 5: ("<i2", 2)}.get(kind, ("u1", 1))
        rows = [np.frombuffer(raw, form, many & 15, start + each * i).astype(float).round(4).tolist() for i in range(n)]
        print("   CHANNEL", c, "kind", kind, "count", many, rows)
    index = bytes(tree["m_IndexBuffer"]); print("   INDEX", np.frombuffer(index, "<u4" if tree["m_IndexFormat"] else "<u2").tolist())

def corners(parts, thing):
    tree = parts.tree(thing); data = tree["m_VertexData"]; n = data["m_VertexCount"]; apart = tree["m_StreamData"]
    raw = parts.apart(thing, apart) if apart["path"] else bytes(data["m_DataSize"]); layout = Lists.layout(tree); out = {}
    for c, (start, kind, each, *_) in layout.items():
        many = data["m_Channels"][c]["dimension"]
        if kind == 1: out[c] = np.array([np.frombuffer(raw, "<f2", many & 15, start + each * i) for i in range(n)], dtype=float)
        if kind == 0: out[c] = np.array([np.frombuffer(raw, "<f4", many, start + each * i) for i in range(n)], dtype=float)
    index = bytes(tree["m_IndexBuffer"]); return out, np.frombuffer(index, "<u4" if tree["m_IndexFormat"] else "<u2").reshape(-1, 3)

def oval(im, points, ids, channel, size=300):
    """What a texture looks like on the background mesh, seen from the front."""
    im = im.convert("RGB"); px = np.asarray(im, float); h, w, _ = px.shape
    at, uv = points[0], points[channel]
    out = np.full((int(size * 1.25), size, 3), 255, float)
    # right = -x, up = -z
    for a, b, c in ids:
        A = np.array([[-at[i][0], -at[i][2], 1] for i in (a, b, c)]); inv = np.linalg.pinv(A)
        ys, xs = np.mgrid[0:out.shape[0], 0:size]; r = (xs + .5) / size * 1.6 - 0.8; u = 1.5 - (ys + .5) / size * 1.6 - 0.0
        P = np.stack([r, u - 0.0, np.ones_like(r)], -1); lam = P @ inv
        inside = (lam > -1e-6).all(-1); t = lam[inside] @ uv[[a, b, c]]
        X = np.clip((t[:, 0] % 1) * w, 0, w - 1).astype(int); Y = np.clip((1 - t[:, 1] % 1) * h, 0, h - 1).astype(int); out[inside] = px[Y, X]
    return Image.fromarray(out.astype("uint8"))

def loops(at, ids):
    """The outlines of a flat mesh: lists of places, points that are at the same place count once."""
    key, index = {}, []
    for p in at.round(4).tolist(): index.append(key.setdefault(tuple(p), len(key)))
    places = np.array(list(key)); edges = {}
    for t in ids:
        t = [index[i] for i in t]
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])): edges.setdefault((min(a, b), max(a, b)), []).append(1)
    near = {}
    for (a, b), n in edges.items():
        if len(n) == 1 and a != b: near.setdefault(a, set()).add(b); near.setdefault(b, set()).add(a)
    out, left = [], set(near)
    while left:
        todo, group = [left.pop()], []
        while todo:
            a = todo.pop(); group.append(a)
            for b in near[a]:
                if b in left: left.remove(b); todo.append(b)
        out.append(places[group])
    return out

def plane_fit(at, uv):
    A = np.c_[-at[:, 0], -at[:, 2], np.ones(len(at))]
    return np.array([np.linalg.lstsq(A, uv[:, k], rcond=None)[0] for k in (0, 1)])

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    collectible = card_links.read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: c for c, n in parts.cards.items() if c in collectible}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    done = set()
    for card, tree in sorted(found.items()):
        path = tree["m_DiamondPlaneRTT_Hand"]
        if card.startswith("HERO") or not path or path in done: continue
        done.add(path); thing = parts.numbered(number(path), "GameObject"); s = Scene(parts, thing); m = next(n.mesh for n in s.nodes if n.mesh)
        print("PLANE", card, path.split(":")[0], [(n.name, n.at) for n in s.nodes])
        if card in ("BE_259", "BE_004", "GDB_472"): channels(parts, m)
        else:
            t = parts.tree(m); print("MESH", t["m_Name"], [(i, c["dimension"], c["format"]) for i, c in enumerate(t["m_VertexData"]["m_Channels"]) if c["dimension"]], "center", t["m_LocalAABB"])
