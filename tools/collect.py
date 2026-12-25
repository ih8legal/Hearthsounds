"""Scratch: gathers all the parts that cards are drawn with, once per game version (kept in the job's cache)."""
import collections, json, os, pathlib, pickle, sys, time
import numpy as np
from parts import Store

CACHE = pathlib.Path("/tmp/cache/parts.pkl")
P = {"Ally": "d00eb0f79080e0749993fe4619e9143d", "Ally_Premium": "b0f0a4abee3293540830967b829f2bec", "Ally_Diamond": "5fdbef3fa7e0c05419050d01202a85d3", "Ability": "3c3f5189f0d0b3745a1c1ca21d41efe0", "Ability_Premium": "5105f461bc4a48e4c8bf452b93cfd772", "Weapon": "30888a1fdca5c6c43abcc5d9dca55783", "Weapon_Premium": "c7736007f7a350942bbe40e466ac357c", "Hero": "a977c49edb5fb5d4c8dee4d2344d1395", "Hero_Premium": "aca669662daf766449cd351fe4691f8f", "Location": "bc312fcf691884a40967dae38d4d8b79", "Location_Premium": "7de3ab2e9ed39f84fae0b6376494577b", "Skin": "ed2af57fa6b571741ab047c2c3e0e663", "Skin_Diamond": "1a326c865ba7db441afbdaa681e518e5", "Colors": "b30c8322821f1524d9e08a59e78e2c85"}
FORMATS = {0: (np.float32, 4), 1: (np.float16, 2), 2: (np.uint8, 1), 3: (np.int8, 1), 4: (np.uint16, 2), 5: (np.int16, 2)}

class Gather:
    def __init__(self, store):
        self.s = store; self.materials, self.meshes, self.textures, self.fonts, self.prefabs = {}, {}, {}, {}, {}; self.odd = collections.Counter()
    def key(self, at): return at and f"{at[0]}|{at[1]}"
    def lost(self, at): return not at or at[0].startswith("?")
    def texture(self, at):
        if self.lost(at): return self.key(at)
        k = self.key(at)
        if k not in self.textures:
            t = self.s.tree(at); row = {"name": t["m_Name"], "kind": self.s.kind(at), "size": (t.get("m_Width"), t.get("m_Height")), "format": t.get("m_TextureFormat"), "mips": t.get("m_MipCount"), "wrap": (t["m_TextureSettings"]["m_WrapU"], t["m_TextureSettings"]["m_WrapV"]), "srgb": t.get("m_ColorSpace")}
            try:
                if row["kind"] == "Texture2D": row["image"] = np.asarray(self.s.file(at[0])._things[at[1]].read().image.convert("RGBA")).copy()
            except Exception as e: self.odd[f"{row['name']}: {e!r}"[:120]] += 1
            self.textures[k] = row
        return k
    def shader(self, at):
        return self.key(at) if self.lost(at) else self.s.tree(at)["m_ParsedForm"]["m_Name"]
    def material(self, at):
        if self.lost(at): return self.key(at)
        k = self.key(at)
        if k not in self.materials:
            t = self.s.tree(at); p = t["m_SavedProperties"]
            self.materials[k] = {"name": t["m_Name"], "shader": self.shader(self.s.follow(at[0], t["m_Shader"])), "queue": t.get("m_CustomRenderQueue"), "keywords": t.get("m_ValidKeywords"),
                "textures": {n: (self.texture(self.s.follow(at[0], e["m_Texture"])), tuple(e["m_Scale"].values()), tuple(e["m_Offset"].values())) for n, e in p["m_TexEnvs"] if e["m_Texture"]["m_PathID"]},
                "floats": dict(p["m_Floats"]), "colors": {n: tuple(c.values()) for n, c in p["m_Colors"]}}
        return k
    def mesh(self, at):
        if self.lost(at): return self.key(at)
        k = self.key(at)
        if k not in self.meshes:
            t = self.s.tree(at); v = t["m_VertexData"]; n = v["m_VertexCount"]; data = bytes(v["m_DataSize"])
            st = t.get("m_StreamData") or {}
            if st.get("path"):
                f = self.s.file(at[0])._things[at[1]]; name = st["path"].split("/")[-1]
                res = f.assets_file.parent.files[name]; res.Position = st["offset"]; data = res.read_bytes(st["size"])
            strides = collections.defaultdict(int)
            for c in v["m_Channels"]:
                d = c["dimension"] & 15
                if d: strides[c["stream"]] = max(strides[c["stream"]], c["offset"] + FORMATS[c["format"]][1] * d)
            starts, at0 = {}, 0
            for s in sorted(strides):
                strides[s] = (strides[s] + 3) // 4 * 4; starts[s] = at0; at0 = (at0 + strides[s] * n + 15) // 16 * 16
            row = {"name": t["m_Name"], "count": n, "sub": [(x["firstByte"], x["indexCount"], x["topology"], x["baseVertex"]) for x in t["m_SubMeshes"]]}
            for i, name in ((0, "pos"), (1, "normal"), (3, "color"), (4, "uv0"), (5, "uv1"), (6, "uv2"), (7, "uv3")):
                c = v["m_Channels"][i]; d = c["dimension"] & 15
                if not d: continue
                kind, size = FORMATS[c["format"]]
                b = np.frombuffer(data, np.uint8)[starts[c["stream"]]:starts[c["stream"]] + strides[c["stream"]] * n].reshape(n, strides[c["stream"]])
                row[name] = b[:, c["offset"]:c["offset"] + size * d].copy().view(kind).astype(np.float32) / (255 if kind is np.uint8 else 1)
            row["index"] = np.frombuffer(bytes(t["m_IndexBuffer"]), np.uint16 if t["m_IndexFormat"] == 0 else np.uint32).astype(np.uint32); row["wide"] = 2 if t["m_IndexFormat"] == 0 else 4
            row["bones"] = len(t.get("m_BindPose") or []); row["shapes"] = len((t.get("m_Shapes") or {}).get("channels", []))
            self.meshes[k] = row
        return k
    def script(self, name, tree):
        at = self.s.follow(name, tree["m_Script"])
        return self.key(at) if self.lost(at) else self.s.tree(at)["m_ClassName"]
    def walk(self, name, place):
        f = self.s.file(name); t = f.tree(place); node = {"name": t["m_Name"], "active": bool(t["m_IsActive"]), "id": place, "parts": [], "below": []}
        for c in f._components(place):
            k = f.kind(c)
            if k is None: continue
            x = f.tree(c)
            if k in ("Transform", "RectTransform"):
                node["place"] = [list(x["m_LocalPosition"].values()), list(x["m_LocalRotation"].values()), list(x["m_LocalScale"].values())]; below = x["m_Children"]
            elif k == "MeshFilter": node["mesh"] = self.mesh(self.s.follow(name, x["m_Mesh"]))
            elif k in ("MeshRenderer", "SkinnedMeshRenderer"):
                node["draw"] = {"on": bool(x["m_Enabled"]), "id": c, "materials": [self.material(self.s.follow(name, m)) for m in x["m_Materials"]], "order": x.get("m_SortingOrder")}
                if k == "SkinnedMeshRenderer": node["mesh"] = self.mesh(self.s.follow(name, x["m_Mesh"])); node["skinned"] = True
            elif k == "MonoBehaviour":
                fields = {a: b for a, b in x.items() if a not in ("m_GameObject", "m_Script")}; cls = self.script(name, x)
                node["parts"].append({"class": cls, "id": c, "fields": fields})
                if cls == "UberText" and fields["m_Font"]["m_PathID"]:
                    at = self.s.follow(name, fields["m_Font"]); fields["font"] = self.key(at)
                    if not self.lost(at) and fields["font"] not in self.fonts: self.fonts[fields["font"]] = self.s.tree(at)
            else: node["parts"].append({"kind": k, "id": c})
        node["below"] = [self.walk(name, f.owner(c["m_PathID"])) for c in below if f.kind(c["m_PathID"])]
        return node
    def prefab(self, name, guid):
        if name in self.prefabs or guid not in self.s.where or self.s.where[guid] not in self.s.reader.names: return
        at = self.s.by_number(guid); self.prefabs[name] = {"bundle": at[0], "tree": self.walk(*at)}
        print("GOT", name, at, flush=True); self.nested(self.prefabs[name]["tree"])
    def nested(self, node):
        for p in node["parts"]:
            r = p.get("fields", {}).get("m_Prefab") if p.get("class") == "NestedPrefab" else None
            if r: self.prefab(r.split(".prefab")[0], r.split(":")[1])
        for b in node["below"]: self.nested(b)
    def by_ref(self, ref, kind):
        """A thing that a script names as "name.tif:number"."""
        n = ref.split(":")[-1]
        if self.s.where.get(n) not in self.s.reader.names: return None
        return getattr(self, kind)(self.s.by_number(n))

def tables(reader, names):
    return {t["m_Name"]: next(r for r in t.values() if isinstance(r, list)) for t in reader.one("dbf.unity3d").scripts(names)}

def load():
    if CACHE.exists(): return pickle.loads(CACHE.read_bytes())
    s = Store(); g = Gather(s)
    for n, guid in P.items(): g.prefab(n, guid)
    refs = {}
    def strings(x):
        if isinstance(x, str):
            if ":" in x: yield x
        elif isinstance(x, dict):
            for v in x.values(): yield from strings(v)
        elif isinstance(x, list):
            for v in x: yield from strings(v)
    for part in g.prefabs["Colors"]["tree"]["parts"]:
        for r in strings(part.get("fields", {})): refs[r] = g.by_ref(r, "material" if ".mat:" in r else "texture")
    extra = {}
    for n, x in g.prefabs.items():
        actor = next((q["fields"] for q in x["tree"]["parts"] if q.get("class") == "Actor"), {})
        for f in ("m_spellDescriptionMeshNeutral", "m_spellDescriptionMeshSchool"):
            if actor.get(f, {}).get("m_PathID"): extra[n, f] = g.mesh(s.follow(x["bundle"], actor[f]))
    t = tables(s.reader, {"CARD_SET", "CARD_SET_TIMING", "CARD", "CARD_TAG"})
    ids = {c["m_ID"]: c["m_noteMiniGuid"] for c in t["CARD"]}; tags = collections.defaultdict(dict)
    for x in t.pop("CARD_TAG"):
        if x["m_cardId"] in ids and not x["m_isReferenceTag"]: tags[ids[x["m_cardId"]]][x["m_tagId"]] = x["m_tagValue"]
    tags = {c: v for c, v in tags.items() if v.get(321)}
    sets = {ids[x["m_cardId"]]: x["m_cardSetId"] for x in t.pop("CARD_SET_TIMING") if ids.get(x["m_cardId"]) in tags}
    print("CARD FIELDS", json.dumps(next(c for c in t["CARD"] if c["m_noteMiniGuid"] == "EX1_573"))[:3000])
    marks = {r["m_ID"]: r["m_cardWatermarkTexture"] for r in t["CARD_SET"] if r["m_cardWatermarkTexture"]}
    own = {c["m_noteMiniGuid"]: c["m_watermarkTextureOverride"] for c in t["CARD"] if c.get("m_watermarkTextureOverride")}
    for r in {*marks.values(), *own.values()}: refs[r] = g.by_ref(r, "texture")
    t = {"CARD_SET": t["CARD_SET"]}
    out = {"version": s.game.version, "prefabs": g.prefabs, "materials": g.materials, "meshes": g.meshes, "textures": g.textures, "fonts": g.fonts, "refs": refs, "tables": t, "tags": tags, "sets": sets, "marks": marks, "own_marks": own, "extra": extra, "odd": dict(g.odd)}
    CACHE.parent.mkdir(exist_ok=True); CACHE.write_bytes(pickle.dumps(out)); return out
