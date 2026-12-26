import base64, io, re, sys, traceback
import numpy as np
from PIL import Image
def web(name, image, **more):
    b = io.BytesIO(); image.save(b, "WEBP", method=6, **more); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
if __name__ == '__main__':
    from dia import Dia
    D = Dia(); boards = {}
    for t in D.reader.one("dbf.unity3d").scripts({"BOARD"}):
        for r in next(r for r in t.values() if isinstance(r, list)):
            m = re.match(r"(.+)\.prefab:([0-9a-f]{32})", str(r.get("m_prefab") or ""))
            if m: boards[m[1]] = m[2]
    for name in ("STW", "ICC", "TTN", "WW", "DRG", "DMF", "VSC", "NAX"):
        n = next(n for n in D.nodes(boards[name]) if n.get("mesh") and re.search("play_?surface", n["path"], re.I) and any(q and q["tex"].get("_MainTex") for q in map(D.mat, n["mats"])))
        q = next(q for q in map(D.mat, n["mats"]) if q and q["tex"].get("_MainTex")); web(f"b-{name}", Image.fromarray(D.tex(q["tex"]["_MainTex"][0])["image"]).convert("RGB"), quality=88)
    for ref in ("513cb0dd369e94392a07ca635673e08d", "786da6b44c25c46d39459e873d237292"):
        for n in D.nodes(ref):
            mats = n.get("mats") or [D.parts.follow(n["file"], m) for m in (n.get("ParticleSystemRenderer") or {}).get("m_Materials", []) if m["m_PathID"]] if n.get("file") else n.get("mats") or []
            for x in mats:
                q = D.mat(x)
                if q and q["tex"].get("_MainTex"):
                    t = D.tex(q["tex"]["_MainTex"][0]); print("FX", n["path"], q["name"], q["shader"]["name"], t["name"], t["size"], q["c"], flush=True)
                    if re.search("Dust|Glow|Crack|Ring", t["name"] + n["name"]): web("fx-" + re.sub(r"\W", "", t["name"]), Image.fromarray(t["image"]), lossless=True)
    import cards as C, whole
    try:
        W = whole.Whole(); W.C = C.Cards(W.d, size=(1176, 1617)); print("SIZE", getattr(W.C, "size", None))
        for cid in ("CORE_EX1_298", "ICC_314", "TTN_960", "WW_373", "DRG_026", "DMF_053", "CS2_029"):
            c = next((c for c in W.hsj.values() if c["id"] == cid), None)
            if not c: print("NO CARD", cid); continue
            im = W.draw(c, W.art(cid)); web(f"c-{cid}", Image.fromarray(im), quality=90)
    except Exception: traceback.print_exc(file=sys.stdout)
