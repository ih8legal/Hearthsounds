"""Scratch: how the planes of diamond cards map their picture, and what is behind them."""
import base64, collections, io, json, struct
import numpy as np
from game_files import Game, check, unpack
from game_parts import Lists, Parts
from game_sounds import Reader
from game_frames import PREFABS
from card_links import number
import card_links
from unity_file import UnityFile
WANTED = ("m_DiamondPlaneRTT_Hand", "m_DiamondBackground_Hand", "m_DiamondPlaneRTT_CearColor", "m_DiamondPortraitTexturePath", "m_DiamondModel", "m_PortraitTexturePath")
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = {k: tree.get(k) for k in WANTED}
    return out

def points(parts, thing):
    tree = parts.tree(thing); layout = Lists.layout(tree); n = tree["m_VertexData"]["m_VertexCount"]; apart = tree["m_StreamData"]
    raw = parts.apart(thing, apart) if apart["path"] else bytes(tree["m_VertexData"]["m_DataSize"])
    def read(channel, count):
        start, kind, each, *_ = layout[channel]; form, size = ("<f4", 4) if kind == 0 else ("<f2", 2)
        return np.array([np.frombuffer(raw, form, count, start + each * i) for i in range(n)], dtype=float)
    return read(0, 3), {c: read(c, 2) for c in (4, 5) if c in layout}

def fit(name, at, uvs):
    A = np.c_[at, np.ones(len(at))]
    print("MESH", name, len(at), "from", at.min(0).round(3).tolist(), "to", at.max(0).round(3).tolist())
    for c, uv in uvs.items():
        for k in range(2):
            sol, *_ = np.linalg.lstsq(A, uv[:, k], rcond=None); err = np.abs(A @ sol - uv[:, k]).max(); print("   UV", c - 4, "uv"[k], sol.round(4).tolist(), "worst", round(err, 4), "range", uv[:, k].min().round(3), uv[:, k].max().round(3))

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    name, root = parts.numbered(PREFABS["MINION"]["diamond"]); file = parts.file(name)
    def walk(place, path):
        here = path + "/" + file.tree(place)["m_Name"]
        if "RTT" in here:
            for f in file.parts(place, "MeshFilter"): fit(here.split("/")[-1], *points(parts, parts.follow(name, f["m_Mesh"])))
            t = file.parts(place, "Transform"); print("   TRANSFORM", [(x["m_LocalPosition"], x["m_LocalRotation"], x["m_LocalScale"]) for x in t])
        for c in file.children(place): walk(c, here)
    walk(root, "")
    collectible = card_links.read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: card for card, n in parts.cards.items() if card in collectible}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    seen = set()
    for card, v in sorted(found.items()):
        if card.startswith("HERO"): continue
        for field in WANTED[:2]:
            ref = v[field]
            if ref and ref not in seen:
                seen.add(ref); n = number(ref)
                for kind in ("Mesh",):
                    t = parts.numbered(n, kind) or None
                    if t is None:
                        go = parts.numbered(n); print("ODD", card, field, ref, go and parts.kind(go)); continue
                    print("CARD", card, field); fit(ref.split(".fbx")[0], *points(parts, t))
    # The pictures behind the scenes, small.
    from PIL import Image
    sheet, names = [], []
    for card, v in sorted(found.items()):
        path = v["m_DiamondPortraitTexturePath"]
        if not path or card.startswith("HERO") or path in names: continue
        t = parts.numbered(number(path)); names.append(path)
        if not t: print("NO TEXTURE", card, path); continue
        im = parts.file(t[0])._things[t[1]].read().image.convert("RGB"); print("PORTRAIT", len(sheet), card, path.split(":")[0], im.size); sheet.append(im.resize((400, 400)))
    out = Image.new("RGB", (400 * 5, 400 * ((len(sheet) + 4) // 5)))
    for i, im in enumerate(sheet): out.paste(im, (i % 5 * 400, i // 5 * 400))
    b = io.BytesIO(); out.save(b, "JPEG", quality=80); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN portraits")
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END")
