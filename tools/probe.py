"""Scratch: where the odd models keep the numbers of their points."""
import json, traceback
import numpy as np
from dia import Dia, SIZE, KIND
from dia_all import every
D = Dia(); found = every(D); np.set_printoptions(precision=5, suppress=True, linewidth=200)
for card in ("FP1_030", "REV_934", "TSC_087", "TSC_908", "DMF_188", "TIME_609"):
    try:
        for n in D.nodes(found[card]["guid"]):
            if not n.get("va"): continue
            m = D.parts.tree(n["mesh"]); vd = m["m_VertexData"]; print("MODEL", card, n["name"], "N", n["va"]["VertexCount"], "points", vd["m_VertexCount"], {i: (c["stream"], c["offset"], c["format"], c["dimension"]) for i, c in enumerate(vd["m_Channels"]) if c["dimension"]}); print("  VA", {k: v for k, v in n["va"].items() if k not in ("m_GameObject", "m_Script", "AnimationData")})
            size = max(c["offset"] + SIZE[c["format"]] * (c["dimension"] & 15) for c in vd["m_Channels"] if c["dimension"]); stride = (size + 3) // 4 * 4; data = bytes(vd["m_DataSize"])
            if m["m_StreamData"]["path"]:
                from UnityPy.helpers.ResourceReader import get_resource_data
                s = m["m_StreamData"]; data = get_resource_data(s["path"], D.parts.file(n["mesh"][0])._things[n["mesh"][1]].assets_file, s["offset"], s["size"])
            v = np.frombuffer(data, np.uint8, vd["m_VertexCount"] * stride).reshape(-1, stride); N = n["va"]["VertexCount"]
            for i, c in enumerate(vd["m_Channels"]):
                if not c["dimension"]: continue
                d = c["dimension"] & 15; a = v[:, c["offset"]:c["offset"] + SIZE[c["format"]] * d].copy().view(KIND[c["format"]]).astype(float); print("  CH", i, "fmt", c["format"], "dim", d, "min", a.min(0), "max", a.max(0), "first", a[:3].tolist())
                for k in range(d):
                    x = a[:, k] * N - .5; e = np.abs(x - np.round(x)).max(); y = a[:, k] * N; e2 = np.abs(y - np.round(y)).max()
                    if min(e, e2) < .06: print("    COUNTS", i, "part", k, "off", round(e, 4), round(e2, 4), "from", round(x.min(), 2), "to", round(x.max(), 2))
            print("  MATS", [D.mat(x)["name"] + " " + D.mat(x)["shader"]["name"] for x in n["mats"] if x])
    except Exception: print("FAILED", card); traceback.print_exc()
