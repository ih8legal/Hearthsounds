"""Scratch: the passes of the paint programs that entrances use (their states only), and two materials."""
import collections, contextlib, io, json, pickle
import shade_probe
from game_files import Game
from game_parts import Parts
from unity_file import Reader
def main():
    with contextlib.redirect_stdout(io.StringIO()): shade_probe.main()
    d = pickle.load(open("/tmp/shade.pickle", "rb")); g = Game(); r = Reader(g); parts = Parts(g, r); use = collections.Counter(); mats = collections.defaultdict(collections.Counter)
    for got in d["drawn"].values():
        for k, mode, m in got: n = d["names"].get(d["sh"].get(m)); use[n] += 1; mats[n][m] += 1
    where = {v: k for k, v in d["names"].items()}
    st = lambda s: s.get("name") if s.get("name") not in (None, "<noninit>") else s["val"]
    for name, n in use.most_common(80):
        if not name: continue
        thing = next(s for s, t in d["names"].items() if t == name); form = parts.tree(thing)["m_ParsedForm"]
        for i, sub in enumerate(form["m_SubShaders"]):
            for p in sub["m_Passes"]:
                s = p["m_State"]; b = s["rtBlend0"]; tags = s.get("m_Tags"); tags = dict(tags["tags"] if isinstance(tags, dict) else tags) if tags else {}
                print("PASS", name, n, "sub", i, "of", len(form["m_SubShaders"]), "type", p.get("m_Type"), repr(s.get("m_Name")), "blend", [st(b[f]) for f in ("srcBlend", "destBlend", "srcBlendAlpha", "destBlendAlpha")], "op", st(b["blendOp"]), "mask", st(b["colMask"]), "z", st(s["zWrite"]), st(s["zTest"]), "cull", st(s["culling"]), "offset", st(s["offsetFactor"]), st(s["offsetUnits"]), tags, "names", len(p.get("m_NameIndices") or []))
    for name in ("GenFX_Motes_Set0", "GenFX_Motes_Set8_Unholy", "GenFX_Electric_White_FB", "GenFX_Footprint_Cloven"):
        for m, _ in mats["Hero/AddMultiply/AddMultiply"].most_common():
            t = parts.tree(m)
            if t["m_Name"] == name:
                s = t["m_SavedProperties"]; print("MAT", name, t.get("m_ValidKeywords"), t.get("m_InvalidKeywords"), t["m_CustomRenderQueue"], dict(s["m_Floats"]), {k: [round(x, 2) for x in v.values()] for k, v in s["m_Colors"]}, [(k, (parts.tree(parts.follow(m[0], v["m_Texture"])) or {}).get("m_Name") if v["m_Texture"]["m_PathID"] else None) for k, v in s["m_TexEnvs"]])
                tx = parts.follow(m[0], dict(s["m_TexEnvs"])["_MainTex"]["m_Texture"]); q = parts.tree(tx); print("   TEXTURE", {k: v for k, v in q.items() if not isinstance(v, (bytes, list)) and k not in ("image data", "m_StreamData")}); break
