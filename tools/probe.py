"""Scratch: what is behind a diamond card's scene."""
import base64, collections, io, json
from game_files import Game
from game_parts import Parts
from game_sounds import Reader
from game_frames import PREFABS
import card_links

from unity_file import UnityFile
from game_files import check, unpack
WANTED = ("m_DiamondPlaneRTT_Hand", "m_DiamondBackground_Hand", "m_DiamondPlaneRTT_CearColor", "m_DiamondPortraitTexturePath", "m_DiamondModel")
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = {k: tree.get(k) for k in WANTED}
    return out

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    name, root = parts.numbered(PREFABS["MINION"]["diamond"])
    file = parts.file(name)

    def short(value, depth=0):
        if isinstance(value, dict): return {k: short(v, depth + 1) for k, v in value.items() if k not in ("m_GameObject", "m_Script", "m_EditorHideFlags", "m_EditorClassIdentifier")} if depth < 4 else "..."
        if isinstance(value, (list, tuple)): return [short(v, depth + 1) for v in value[:12]]
        if isinstance(value, float): return round(value, 4)
        return value if not isinstance(value, (bytes, str)) or len(value) < 90 else str(value)[:90]

    def texture(thing):
        return thing and (parts.tree(thing)["m_Name"], thing)

    shown = set()
    def material(thing):
        tree = parts.tree(thing); saved = tree["m_SavedProperties"]; shader = parts.follow(thing[0], tree["m_Shader"]); form = parts.tree(shader)["m_ParsedForm"]
        print("  MATERIAL", tree["m_Name"], "SHADER", form["m_Name"], "QUEUE", tree.get("m_CustomRenderQueue"), "KEYWORDS", tree.get("m_ValidKeywords"))
        print("   TEXTURES", {k: (texture(parts.follow(thing[0], v["m_Texture"])), short(v["m_Scale"]), short(v["m_Offset"])) for k, v in saved["m_TexEnvs"]})
        print("   FLOATS", {k: round(v, 4) for k, v in saved["m_Floats"]}); print("   COLORS", {k: short(v) for k, v in saved["m_Colors"]})
        for k, v in saved["m_TexEnvs"]:
            t = parts.follow(thing[0], v["m_Texture"])
            if t: shown.add(t)
        print("   PROPERTIES", [(p["m_Name"], p["m_Description"], short(p["m_DefValue_0_"]) if "m_DefValue_0_" in p else None, short(p.get("m_DefTexture"))) for p in form["m_PropInfo"]["m_Props"]])
        for s in form["m_SubShaders"][:1]:
            print("   TAGS", short(s.get("m_Tags")))
            for p in s["m_Passes"][:2]:
                state = p["m_State"]; b = state["rtBlend0"]
                print("   PASS", {k: b[k]["val"] for k in ("srcBlend", "destBlend", "srcBlendAlpha", "destBlendAlpha")}, {k: b[k]["name"] for k in ("srcBlend", "destBlend")}, "zwrite", state["zWrite"]["val"], "ztest", state["zTest"]["val"], "tags", short(state.get("m_Tags")))

    def walk(place, path):
        tree = file.tree(place); here = path + "/" + tree["m_Name"]
        if "RTT" in here or "iamond" in tree["m_Name"] or "ortrait" in tree["m_Name"]:
            print("NODE", here, "active", tree["m_IsActive"], "layer", tree["m_Layer"])
            for r in file.parts(place, "MeshRenderer"):
                print("  RENDERER enabled", r["m_Enabled"], "order", r.get("m_SortingOrder"))
                for reference in r["m_Materials"]:
                    t = parts.follow(name, reference)
                    if t and ("RTT" in here): material(t)
            for script in file.parts(place):
                print("  SCRIPT", json.dumps(short(script), default=str)[:1500])
        for c in file.children(place): walk(c, here)
    walk(root, "")

    # The scripts with something about diamonds in them, wherever they are.
    def scripts(place, path):
        tree = file.tree(place); here = path + "/" + tree["m_Name"]
        for script in file.parts(place):
            own = {k: v for k, v in script.items() if "iamond" in k or "RTT" in k or "ClearColor" in k or "RenderToTexture" in k}
            if own: print("FIELDS", here, json.dumps(short(own), default=str)[:1200])
        for c in file.children(place): scripts(c, here)
    scripts(root, "")

    import numpy as np
    from PIL import Image
    sheet = []
    for t in sorted(shown):
        try:
            im = parts.file(t[0])._things[t[1]].read().image.convert("RGBA"); a = np.asarray(im).astype(float)
            print("TEXTURE", parts.tree(t)["m_Name"], im.size, "average", a.reshape(-1, 4).mean(0).round(1).tolist(), "from", a.reshape(-1, 4).min(0).tolist(), "to", a.reshape(-1, 4).max(0).tolist()); sheet.append(im.convert("RGB").resize((256, 256)))
        except Exception as e: print("ODD", t, repr(e)[:200])
    if sheet:
        out = Image.new("RGB", (256 * len(sheet), 256))
        for i, im in enumerate(sheet): out.paste(im, (256 * i, 0))
        b = io.BytesIO(); out.save(b, "JPEG", quality=85); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN behind")
        for i in range(0, len(t), 2000): print(t[i:i + 2000])
        print("SHOT-END")

    # What each diamond card says about it.
    collectible = card_links.read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: card for card, n in parts.cards.items() if card in collectible}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    for card, v in sorted(found.items()):
        c = v["m_DiamondPlaneRTT_CearColor"]
        print("DIAMOND", card, [round(c[k], 3) for k in "rgba"], "plane", (v["m_DiamondPlaneRTT_Hand"] or "-").split(".fbx")[0], "wall", (v["m_DiamondBackground_Hand"] or "-").split(".fbx")[0], "portrait", (v["m_DiamondPortraitTexturePath"] or "-").split(":")[0])
