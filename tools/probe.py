"""Scratch: how a diamond model moves and is painted."""
import collections, json, sys
from game_files import Game, check, unpack
from game_sounds import Reader
from game_parts import Parts
from unity_file import UnityFile
from card_links import read_tables, number
def main():
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    models = {"AV_100": "ddd71056be113ec44bf77e7a685f6dfb", "BE_557": "afc994f689176e942b79cc871c030493", "TIME_609": "e92eb181fe234ef43a1589391e183e6a", "ETC_334": "524924577c1bf21439589996867ed4fb"}
    seen = set()
    def tex(name, r):
        t = parts.follow(name, r)
        if not t: return None
        x = parts.tree(t); return [x.get("m_Name"), x.get("m_Width"), x.get("m_Height"), "fmt", x.get("m_TextureFormat"), "mips", x.get("m_MipCount"), "filter", (x.get("m_TextureSettings") or {}).get("m_FilterMode"), "srgb", x.get("m_ColorSpace"), "in", t[0]]
    for card, guid in models.items():
        name, root = parts.numbered(guid); file = parts.file(name)
        def walk(place, depth):
            f = file.tree(place); below = []
            for c in (c["component"]["m_PathID"] for c in f["m_Component"]):
                kind = file.kind(c)
                if kind is None: continue
                t = file.tree(c)
                if kind in ("Transform", "RectTransform"):
                    below = [file.owner(x["m_PathID"]) for x in t["m_Children"]]; print("AT", card, "  " * depth, f["m_Name"], [round(v, 4) for v in t["m_LocalPosition"].values()], [round(v, 4) for v in t["m_LocalRotation"].values()], [round(v, 4) for v in t["m_LocalScale"].values()])
                elif kind == "MonoBehaviour":
                    s = parts.follow(name, t["m_Script"]); cl = parts.tree(s)["m_ClassName"] if s else "?"
                    if cl != "PlayMakerFSM": print("SCRIPT", card, f["m_Name"], cl, json.dumps({k: v for k, v in t.items() if k not in ("m_GameObject", "m_Script")})[:1800]); [print("   REF", k, tex(name, v)) for k, v in t.items() if isinstance(v, dict) and v.get("m_PathID") and "ex" in k]
                elif kind == "MeshFilter":
                    m = parts.follow(name, t["m_Mesh"])
                    if m: mt = parts.tree(m); print("MESH", card, f["m_Name"], mt["m_Name"], mt["m_VertexData"]["m_VertexCount"], [(i, c["stream"], c["offset"], c["format"], c["dimension"]) for i, c in enumerate(mt["m_VertexData"]["m_Channels"]) if c["dimension"]], [(s["firstByte"], s["indexCount"]) for s in mt["m_SubMeshes"]], {k: [round(x, 3) for x in v.values()] for k, v in mt["m_LocalAABB"].items()}, "compress", mt["m_MeshCompression"])
                elif kind == "MeshRenderer":
                    for r in t["m_Materials"]:
                        mat = parts.follow(name, r)
                        if not mat: continue
                        tr = parts.tree(mat); sh = parts.follow(mat[0], tr["m_Shader"]); sn = parts.tree(sh)["m_ParsedForm"]["m_Name"] if sh else None; sp = tr["m_SavedProperties"]
                        print("MATERIAL", card, f["m_Name"], tr["m_Name"], sn, "queue", tr.get("m_CustomRenderQueue"), "keys", tr.get("m_ValidKeywords") or tr.get("m_ShaderKeywords"), "| TEX", {k: (tex(mat[0], s["m_Texture"]), [*s["m_Scale"].values(), *s["m_Offset"].values()]) for k, s in sp["m_TexEnvs"] if s["m_Texture"]["m_PathID"]}, "| F", {k: round(v, 4) for k, v in sp["m_Floats"]}, "| C", {k: [round(x, 3) for x in v.values()] for k, v in sp["m_Colors"]})
                        if sh and sn not in seen:
                            seen.add(sn); pf = parts.tree(sh)["m_ParsedForm"]; print("SHADER", sn, "props", [(p["m_Name"], p["m_Type"], p.get("m_Description")) for p in pf["m_PropInfo"]["m_Props"]])
                            for sub in pf["m_SubShaders"]:
                                for ps in sub["m_Passes"]: st = ps["m_State"]; print("   PASS", st.get("m_Name"), "blend", [(st["rtBlend0"][k]["val"]) for k in ("srcBlend", "destBlend", "srcBlendAlpha", "destBlendAlpha")], "zwrite", st["zWrite"]["val"], "ztest", st["zTest"]["val"], "cull", st["culling"]["val"], "mask", st["rtBlend0"]["colMask"]["val"], "tags", st.get("m_Tags"))
                elif kind == "PlayableDirector": print("DIRECTOR", card, json.dumps({k: v for k, v in t.items() if k != "m_GameObject"})[:500])
            for b in below:
                if b and depth < 4: walk(b, depth + 1)
        walk(root, 0)
    frame = parts.numbered("5fdbef3fa7e0c05419050d01202a85d3"); file = parts.file(frame[0])
    def look(place, path):
        f = file.tree(place); below = []; p = path + "/" + f["m_Name"]
        for c in (c["component"]["m_PathID"] for c in f["m_Component"]):
            kind = file.kind(c)
            if kind == "Transform": below = [file.owner(x["m_PathID"]) for x in file.tree(c)["m_Children"]]
            if kind == "MonoBehaviour":
                t = file.tree(c); s = parts.follow(frame[0], t["m_Script"]); cl = parts.tree(s)["m_ClassName"] if s else "?"
                if "iamond" in cl or "RTT" in cl: print("FRAME", p, cl, json.dumps({k: v for k, v in t.items() if k not in ("m_GameObject", "m_Script")})[:2500])
                if cl == "Actor": print("ACTOR", json.dumps({k: v for k, v in t.items() if "RTT" in k or "iamond" in k or "ortrait" in k}))
        for b in below:
            if b: look(b, p)
    look(frame[1], "")
main()
