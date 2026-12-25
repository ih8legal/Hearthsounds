"""Scratch: diamond models, read from the game and drawn."""
import base64, io, re
import numpy as np
from PIL import Image
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
def shot(name, image, quality=85):
    b = io.BytesIO(); image.convert("RGB").save(b, "JPEG", quality=quality); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
def trs(t):
    p, q, s = ([t[k][a] for a in ax] for k, ax in (("m_LocalPosition", "xyz"), ("m_LocalRotation", "xyzw"), ("m_LocalScale", "xyz")))
    x, y, z, w = q; n = (x * x + y * y + z * z + w * w) ** .5 or 1; x, y, z, w = x / n, y / n, z / n, w / n
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4); m[:3, :3] = r * np.array(s); m[:3, 3] = p; return m
SIZE = {0: 4, 1: 2, 2: 1, 3: 1, 4: 2, 5: 2, 6: 1, 7: 1, 8: 2, 9: 2, 10: 4, 11: 4}; KIND = {0: "<f4", 1: "<f2", 2: "u1", 3: "i1", 4: "<u2", 5: "<i2", 6: "u1", 7: "i1", 8: "<u2", 9: "<i2", 10: "<u4", 11: "<i4"}
class Dia:
    def __init__(self):
        self.game = Game(); self.reader = Reader(self.game); self.parts = Parts(self.game, self.reader); self._mesh, self._mat, self._tex, self._shader = {}, {}, {}, {}
    def defs(self):
        """card id -> the guid of its diamond model, and the other diamond fields"""
        out = {}
        for cid, (name, place) in self._definitions().items():
            pass
        return out
    def nodes(self, guid):
        name, root = self.parts.numbered(guid); return self.walk(name, root)
    def walk(self, name, root):
        file = self.parts.file(name); out = []
        def go(place, m, path, on, depth):
            f = file.tree(place); comps = [(file.kind(c["component"]["m_PathID"]), c["component"]["m_PathID"]) for c in f["m_Component"]]
            t = next(file.tree(c) for k, c in comps if k in ("Transform", "RectTransform")); here = m @ trs(t); on = on and bool(f["m_IsActive"]); n = {"name": f["m_Name"], "path": path + "/" + f["m_Name"], "on": on, "m": here, "depth": depth, "file": name, "kinds": [k for k, _ in comps], "trs": trs(t)}
            for k, c in comps:
                if k == "MeshFilter": n["mesh"] = self.parts.follow(name, file.tree(c)["m_Mesh"])
                elif k in ("MeshRenderer", "SkinnedMeshRenderer"):
                    r = file.tree(c); n["draw"] = r["m_Enabled"]; n["order"] = r["m_SortingOrder"]; n["mats"] = [self.parts.follow(name, x) for x in r["m_Materials"]]; n["skinned"] = k[0] == "S"
                    if k[0] == "S": n["mesh"] = self.parts.follow(name, r["m_Mesh"])
                elif k == "MonoBehaviour":
                    b = file.tree(c)
                    if "AnimationTexture" in b: n["va"] = b
                    n.setdefault("scripts", []).append({k2: v for k2, v in b.items() if k2 not in ("m_GameObject", "m_Script")})
                elif k in ("ParticleSystem", "ParticleSystemRenderer", "Animator", "PlayableDirector", "Animation"): n[k] = file.tree(c)
            out.append(n)
            for x in t["m_Children"]: go(file.owner(x["m_PathID"]), here, n["path"], on, depth + 1)
        go(root, np.eye(4), "", True, 0); return out
    def mesh(self, thing):
        if thing not in self._mesh:
            m = self.parts.tree(thing); vd = m["m_VertexData"]; n = vd["m_VertexCount"]; ch = vd["m_Channels"]; data = bytes(vd["m_DataSize"])
            if m["m_StreamData"]["path"]:
                from UnityPy.helpers.ResourceReader import get_resource_data
                s = m["m_StreamData"]; data = get_resource_data(s["path"], self.parts.file(thing[0])._things[thing[1]].assets_file, s["offset"], s["size"])
            streams = max(c["stream"] for c in ch) + 1; at = 0; got = {}
            for s in range(streams):
                cs = [c for c in ch if c["stream"] == s and c["dimension"]]
                if not cs: continue
                stride = (max(c["offset"] + SIZE[c["format"]] * (c["dimension"] & 15) for c in cs) + 3) // 4 * 4; at = (at + 15) // 16 * 16; v = np.frombuffer(data, np.uint8, n * stride, at).reshape(n, stride); at += n * stride
                for i, c in enumerate(ch):
                    if c in cs and c["stream"] == s and c["dimension"]:
                        d = c["dimension"] & 15; a = v[:, c["offset"]:c["offset"] + SIZE[c["format"]] * d].copy().view(KIND[c["format"]]).astype(np.float32); got[i] = a / {2: 255, 3: 127, 4: 65535, 5: 32767}.get(c["format"], 1)
            ib = np.frombuffer(bytes(m["m_IndexBuffer"]), "<u4" if m["m_IndexFormat"] else "<u2").astype(np.uint32); w = 4 if m["m_IndexFormat"] else 2
            subs = [ib[s["firstByte"] // w: s["firstByte"] // w + s["indexCount"]] + s["baseVertex"] for s in m["m_SubMeshes"]]
            z = lambda k: np.zeros((n, k), np.float32)
            self._mesh[thing] = {"name": m["m_Name"], "n": n, "pos": got[0][:, :3], "nor": got.get(1, z(3))[:, :3], "col": got.get(3, np.ones((n, 4), np.float32)), "uv": got.get(4, z(2))[:, :2], "uv2": got.get(5, z(2))[:, :2], "uv3": got.get(6, z(2))[:, :2], "num": max((got[k][:, :2] for k in (5, 6, 7, 8) if k in got), key=lambda a: (np.abs(a[:, 1] - .50196) < .001).sum(), default=z(2)), "has": sorted(got), "subs": subs, "comp": m.get("m_MeshCompression"), "shapes": len(m.get("m_Shapes", {}).get("channels", []))}
        return self._mesh[thing]
    def mat(self, thing):
        if thing is None: return None
        if thing not in self._mat:
            t = self.parts.tree(thing); p = t["m_SavedProperties"]; pair = lambda x: list(x.items()) if isinstance(x, dict) else [tuple(y) if not isinstance(y, dict) else tuple(y.values()) for y in x]
            tex = {}
            for k, v in pair(p["m_TexEnvs"]):
                r = self.parts.follow(thing[0], v["m_Texture"])
                if r: tex[k] = (r, [*v["m_Scale"].values()], [*v["m_Offset"].values()])
            s = self.parts.follow(thing[0], t["m_Shader"]); self._mat[thing] = {"name": t["m_Name"], "shader": self.shader(s), "queue": t["m_CustomRenderQueue"], "keys": t.get("m_ValidKeywords") or t.get("m_ShaderKeywords"), "tex": tex, "f": dict(pair(p["m_Floats"])), "c": {k: [*v.values()] for k, v in pair(p["m_Colors"])}, "thing": thing}
        return self._mat[thing]
    def shader(self, thing):
        if thing is None: return None
        if thing not in self._shader:
            t = self.parts.tree(thing); f = t["m_ParsedForm"]; subs = f["m_SubShaders"]; st = [p["m_State"] for p in subs[0]["m_Passes"]] if subs else []
            def val(x): return x["name"] if x.get("name") and x["name"] != "<noninit>" else x["val"]
            passes = [{"blend": [val(s["rtBlend0"][k]) for k in ("srcBlend", "destBlend", "srcBlendAlpha", "destBlendAlpha", "blendOp")], "mask": val(s["rtBlend0"]["colMask"]), "cull": val(s["culling"]), "ztest": val(s["zTest"]), "zwrite": val(s["zWrite"]), "tags": s["m_Tags"]} for s in st]
            self._shader[thing] = {"name": f["m_Name"], "tags": subs[0]["m_Tags"] if subs else None, "passes": passes, "defaults": {p["m_Name"]: (p["m_Type"], [p[f"m_DefValue[{i}]"] for i in range(4)] if "m_DefValue[0]" in p else p.get("m_DefValue"), (p.get("m_DefTexture") or {}).get("m_DefaultName")) for p in f["m_PropInfo"]["m_Props"]}}
        return self._shader[thing]
    def tex(self, thing):
        if thing not in self._tex:
            T = self.parts.file(thing[0])._things[thing[1]].read(); s = T.m_TextureSettings
            self._tex[thing] = {"name": T.m_Name, "size": (T.m_Width, T.m_Height), "format": int(T.m_TextureFormat), "wrap": (s.m_WrapU, s.m_WrapV), "filter": s.m_FilterMode, "image": np.asarray(T.image.convert("RGBA")), "raw": T}
        return self._tex[thing]
def movement(va, tex, mesh):
    """frame -> how far every point of the mesh is from its place"""
    N, F = va["VertexCount"], va["RecordedFrameCount"]; W, H = tex["size"]; td = tex["image"].astype(np.float32); rows = -(-N * F // W); idx = np.clip(np.round(mesh["num"][:, 0] * N - .5).astype(int), 0, N - 1)
    A, B = td[:rows].reshape(-1, 4)[:N * F].reshape(F, N, 4), td[rows + 1:2 * rows + 1].reshape(-1, 4)[:N * F].reshape(F, N, 4)
    dec = lambda p, i: (p[..., i] + p[..., i + 1] / 255) / 255
    d = np.stack([dec(A, 0), dec(A, 2), dec(B, 0)], 2) - .5; n = np.round(dec(B, 2) * 255); d = d * (n * .02 - .02)[..., None]
    return d[:, idx][..., (0, 2, 1)] * np.array((-1, 1, 1), np.float32)
