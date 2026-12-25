"""Scratch: the parts a card is made of, by name and place."""
import base64, collections, json, lzma, sys, time
from parts import Store
S = Store(); t0 = time.time()
P = {"Ally": "d00eb0f79080e0749993fe4619e9143d", "Ally_Premium": "b0f0a4abee3293540830967b829f2bec", "Ally_Diamond": "5fdbef3fa7e0c05419050d01202a85d3", "Ability": "3c3f5189f0d0b3745a1c1ca21d41efe0", "Ability_Premium": "5105f461bc4a48e4c8bf452b93cfd772", "Weapon": "30888a1fdca5c6c43abcc5d9dca55783", "Weapon_Premium": "c7736007f7a350942bbe40e466ac357c", "Hero": "a977c49edb5fb5d4c8dee4d2344d1395", "Hero_Premium": "aca669662daf766449cd351fe4691f8f", "Location": "bc312fcf691884a40967dae38d4d8b79", "Location_Premium": "7de3ab2e9ed39f84fae0b6376494577b", "Skin": "ed2af57fa6b571741ab047c2c3e0e663", "Skin_Diamond": "1a326c865ba7db441afbdaa681e518e5"}
materials, meshes, textures, shaders = {}, {}, {}, {}
def key(at): return f"{at[0]}|{at[1]}"
def texture(at):
    if not at or at[0].startswith("?"): return at and key(at)
    k = key(at)
    if k not in textures:
        t = S.tree(at); textures[k] = {"name": t["m_Name"], "kind": S.kind(at), **{f: t.get(f) for f in ("m_Width", "m_Height", "m_TextureFormat", "m_MipCount", "m_TextureSettings")}}
    return k
def shader(at):
    if not at or at[0].startswith("?"): return at and key(at)
    k = key(at)
    if k not in shaders: shaders[k] = S.tree(at)["m_ParsedForm"]["m_Name"]
    return shaders[k]
def material(at):
    if not at or at[0].startswith("?"): return at and key(at)
    k = key(at)
    if k not in materials:
        t = S.tree(at); p = t["m_SavedProperties"]
        materials[k] = {"name": t["m_Name"], "shader": shader(S.follow(at[0], t["m_Shader"])), "queue": t.get("m_CustomRenderQueue"), "keywords": t.get("m_ValidKeywords"),
            "textures": {n: [texture(S.follow(at[0], e["m_Texture"])), e["m_Scale"], e["m_Offset"]] for n, e in p["m_TexEnvs"] if e["m_Texture"]["m_PathID"]},
            "floats": dict(p["m_Floats"]), "colors": dict(p["m_Colors"])}
    return k
def mesh(at):
    if not at or at[0].startswith("?"): return at and key(at)
    k = key(at)
    if k not in meshes:
        t = S.tree(at); meshes[k] = {"name": t["m_Name"], "sub": t["m_SubMeshes"], "count": t["m_VertexData"]["m_VertexCount"], "channels": t["m_VertexData"]["m_Channels"], "compression": t.get("m_MeshCompression"), "stream": t.get("m_StreamData"), "bounds": t.get("m_LocalAABB")}
    return k
def script(name, tree):
    at = S.follow(name, tree["m_Script"])
    return S.tree(at)["m_ClassName"] if at and not at[0].startswith("?") else at and key(at)
def walk(name, place):
    f = S.file(name); t = f.tree(place); node = {"name": t["m_Name"], "active": t["m_IsActive"], "layer": t["m_Layer"], "id": place, "parts": []}
    for c in f._components(place):
        k = f.kind(c)
        if k is None: continue
        x = f.tree(c)
        if k in ("Transform", "RectTransform"):
            node["place"] = [list(x["m_LocalPosition"].values()), list(x["m_LocalRotation"].values()), list(x["m_LocalScale"].values())]; node["below"] = x["m_Children"]; node["tid"] = c
        elif k == "MeshFilter": node["mesh"] = mesh(S.follow(name, x["m_Mesh"]))
        elif k in ("MeshRenderer", "SkinnedMeshRenderer"):
            node["draw"] = {"on": x["m_Enabled"], "id": c, "materials": [material(S.follow(name, m)) for m in x["m_Materials"]], "order": x.get("m_SortingOrder")}
            if k == "SkinnedMeshRenderer": node["mesh"] = mesh(S.follow(name, x["m_Mesh"])); node["skinned"] = True
        elif k == "MonoBehaviour": node["parts"].append({"class": script(name, x), "id": c, "fields": {a: b for a, b in x.items() if a not in ("m_GameObject", "m_Script")}})
        else: node["parts"].append({"kind": k, "id": c})
    node["below"] = [walk(name, f.owner(c["m_PathID"])) for c in node.get("below", []) if f.kind(c["m_PathID"])]
    return node
out = {}
for n, g in P.items():
    at = S.by_number(g); out[n] = {"bundle": at[0], "outside": S.file(at[0]).outside, "tree": walk(*at)}
    print("GOT", n, at, round(time.time() - t0), flush=True)
data = json.dumps({"prefabs": out, "materials": materials, "meshes": meshes, "textures": textures}, separators=(",", ":"))
b = base64.b64encode(lzma.compress(data.encode())).decode()
print("SIZE", len(data), len(b), len(materials), len(meshes), len(textures))
print("BLOB-BEGIN")
for i in range(0, len(b), 4000): print(b[i:i + 4000])
print("BLOB-END")
