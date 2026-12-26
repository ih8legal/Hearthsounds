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
        start, kind, each, *_ = one; many = data["m_Channels"][c]["dimension"]
        form, size = {0: ("<f4", 4), 1: ("<f2", 2), 2: ("u1", 1), 3: ("i1", 1), 4: ("<u2", 2), 5: ("<i2", 2)}.get(kind, ("u1", 1))
        rows = [np.frombuffer(raw, form, many & 15, start + each * i).astype(float).round(4).tolist() for i in range(n)]
        print("   CHANNEL", c, "kind", kind, "count", many, rows)
    index = bytes(tree["m_IndexBuffer"]); print("   INDEX", np.frombuffer(index, "<u4" if tree["m_IndexFormat"] else "<u2").tolist())

def corners(parts, thing):
    tree = parts.tree(thing); data = tree["m_VertexData"]; n = data["m_VertexCount"]; apart = tree["m_StreamData"]
    raw = parts.apart(thing, apart) if apart["path"] else bytes(data["m_DataSize"]); layout = Lists.layout(tree); out = {}
    for c, (start, kind, each, *_) in layout.items():
        many = data["m_Channels"][c]["dimension"]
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

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    name, root = parts.numbered(PREFABS["MINION"]["diamond"]); file = parts.file(name); walls = []
    def walk(place):
        if file.tree(place)["m_Name"] == "PortraitFrame_RTT_background":
            for f in file.parts(place, "MeshFilter"): walls.append(parts.follow(name, f["m_Mesh"]))
        for c in file.children(place): walk(c)
    walk(root)
    wall, ids = corners(parts, walls[0])
    collectible = card_links.read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: c for c, n in parts.cards.items() if c in collectible}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    seen, sheet = set(), []
    for card, tree in sorted(found.items()):
        for field in ("m_DiamondBackground_Hand",):
            if tree[field]:
                print("FIELD", card, field, tree[field])
                s = Scene(parts, parts.numbered(number(tree[field]), "GameObject"))
                for n in s.nodes:
                    if n.mesh and tree[field] not in seen:
                        seen.add(tree[field]); channels(parts, n.mesh)
                        own, own_ids = corners(parts, n.mesh); art = parts.numbered(number(tree["m_PortraitTexturePath"])); im = parts.file(art[0])._things[art[1]].read().image
                        for c in (4, 5, 6):
                            if c in own: sheet.append((f"{card} art ch{c}", oval(im, own, own_ids, c)))
        path = tree["m_DiamondPortraitTexturePath"]
        if card.startswith("HERO") or not path or path in seen: continue
        seen.add(path); t = parts.numbered(number(path)); im = parts.file(t[0])._things[t[1]].read().image
        sheet.append((card + " ch6", oval(im, wall, ids, 6)))
        if card in ("SW_081", "BE_259"): sheet.append((card + " ch4", oval(im, wall, ids, 4)))
    from PIL import ImageDraw
    out = Image.new("RGB", (300 * 7, 375 * ((len(sheet) + 6) // 7)))
    for i, (title, im) in enumerate(sheet): out.paste(im, (i % 7 * 300, i // 7 * 375)); ImageDraw.Draw(out).text((i % 7 * 300 + 4, i // 7 * 375 + 4), title, fill="red"); print("OVAL", i, title)
    show(out, "ovals", 85)
