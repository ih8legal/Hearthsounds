"""Scratch: what is in the models for the planes, and which parts of their pictures the figures use."""
import base64, io, json
import numpy as np
from PIL import Image, ImageDraw
from game_files import Game, check, unpack
from game_parts import Lists, Parts
from game_sounds import Reader
from diamond_models import Models, Scene
from card_links import number
import card_links
from unity_file import UnityFile
CARDS = ("SW_081", "SW_448", "BAR_048", "BAR_078", "SCH_351", "BE_259", "EX1_298", "AV_223", "AV_100", "REV_934", "RLK_713", "TSC_908", "LOE_011", "CFM_637", "AV_143", "AV_284")
def about(job):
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

def mesh_of(parts, thing):
    tree = parts.tree(thing); layout = Lists.layout(tree); n = tree["m_VertexData"]["m_VertexCount"]; apart = tree["m_StreamData"]
    raw = parts.apart(thing, apart) if apart["path"] else bytes(tree["m_VertexData"]["m_DataSize"])
    def read(channel, count):
        start, kind, each, *_ = layout[channel]; form, size = ("<f4", 4) if kind == 0 else ("<f2", 2)
        return np.array([np.frombuffer(raw, form, count, start + each * i) for i in range(n)], dtype=float)
    index = bytes(tree["m_IndexBuffer"]); wide = tree["m_IndexFormat"]; ids = np.frombuffer(index, "<u4" if wide else "<u2")
    size = 4 if wide else 2
    pieces = [ids[s["firstByte"] // size:s["firstByte"] // size + s["indexCount"]].reshape(-1, 3) + s["baseVertex"] for s in tree["m_SubMeshes"]]
    return tree["m_Name"], read(0, 3), read(4, 2), pieces

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    cards = {n: card for card, n in parts.cards.items() if card in CARDS}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    makes = Models(parts, reader.unity)
    for card in CARDS:
        tree = found.get(card)
        if not tree: print("NONE", card); continue
        for field in ("m_DiamondPlaneRTT_Hand", "m_DiamondPlaneRTT_Play", "m_DiamondBackground_Hand", "m_DiamondBackground_Play"):
            if not tree[field]: continue
            thing = parts.numbered(number(tree[field]), "GameObject")
            if not thing: print("FBX", card, field, "no object"); continue
            s = Scene(parts, thing)
            print("FBX", card, field, tree[field].split(":")[0], [(n.name, n.active, n.mesh and parts.tree(n.mesh)["m_Name"], n.drawn, [round(x, 3) for a in n.at for x in a] if n.at else None, [m and makes.materials[m]["tree"]["m_Name"] for m in n.materials]) for n in s.nodes])
        scene = Scene(parts, parts.numbered(number(tree["m_DiamondModel"]), "GameObject"))
        texture = parts.numbered(number(tree["m_DiamondPortraitTexturePath"])) if tree["m_DiamondPortraitTexturePath"] else None
        seen = None
        for i, node in enumerate(scene.nodes):
            if not (node.mesh and node.recording): continue
            name, at, uv, pieces = mesh_of(parts, node.mesh)
            m = [k and makes.materials[k] for k in node.materials]
            t = texture or next(x["textures"]["_MainTex"][0] for x in m if x and "_MainTex" in x["textures"])
            im = parts.file(t[0])._things[t[1]].read().image.convert("RGB").resize((700, 700)); left = im.copy(); d = ImageDraw.Draw(im)
            colors = ["#ff0000", "#00ff00", "#00a0ff", "#ffff00", "#ff00ff", "#ffffff"]
            for p, tri in enumerate(pieces):
                for a in tri:
                    q = [(uv[x][0] % 1.0000001 * 700, (1 - uv[x][1] % 1.0000001) * 700) for x in a]; d.polygon(q, outline=colors[p % 6])
            pair = Image.new("RGB", (1400, 700)); pair.paste(left, (0, 0)); pair.paste(im, (700, 0)); show(pair, f"uv-{card}-{i}", 72)
            # The largest triangles: a flat background would be one of few large ones.
            for p, tri in enumerate(pieces):
                e1, e2 = at[tri[:, 1]] - at[tri[:, 0]], at[tri[:, 2]] - at[tri[:, 0]]; area = np.linalg.norm(np.cross(e1, e2), axis=1) / 2; big = np.argsort(-area)[:4]
                print("BIG", card, i, name, "piece", p, "of", len(tri), "size", (at.max(0) - at.min(0)).round(4).tolist(), [(round(float(area[b]), 6), at[tri[b]].round(3).tolist(), uv[tri[b]].round(3).tolist()) for b in big])
