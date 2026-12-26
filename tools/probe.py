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
            if tree.get("m_DiamondModel"): out[n] = {k: v for k, v in tree.items() if "Diamond" in k}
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

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    print("PREFABS", json.dumps(PREFABS, default=str)[:1500])
    for which in PREFABS["MINION"]:
        if "diamond" not in which: continue
        name, root = parts.numbered(PREFABS["MINION"][which]); file = parts.file(name)
        def walk(place, path):
            here = path + "/" + file.tree(place)["m_Name"]
            if "RTT" in here:
                print("NODE", here)
                for f in file.parts(place, "MeshFilter"): channels(parts, parts.follow(name, f["m_Mesh"]))
            for c in file.children(place): walk(c, here)
        walk(root, "")
    from unity_file import UnityFile
    found = {}
    cards = {n: c for n, c in parts.cards.items() if c in ("CORE_FP1_030", "FP1_030")}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    for card, tree in found.items():
        for field in ("m_DiamondBackground_Hand", "m_DiamondBackground_Play"):
            print("FIELD", card, field, tree[field])
            if tree[field]:
                thing = parts.numbered(number(tree[field]), "GameObject"); s = Scene(parts, thing)
                for n in s.nodes:
                    if n.mesh: channels(parts, n.mesh)
