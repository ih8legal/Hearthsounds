"""Scratch: whole cards with a clear background."""
import base64, io, os, subprocess, sys, traceback
import numpy as np
from PIL import Image
from match import get
from like import Like
def web(name, image, **more):
    b = io.BytesIO(); image.save(b, "WEBP", method=6, **more); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
if __name__ == '__main__':
    if not os.path.exists("/tmp/cache/game-frames-e.json"): subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-e.json"], check=True)
    L = Like(path="/tmp/cache/game-frames-e.json", size=(1176, 1617)); by = {c["id"]: c for c in L.hsj.values()}
    print("KINDS", {k: list(v) for k, v in L.d["frames"].items()}); print("SKIN", [(p.get("only"), p.get("use"), p["paint"]) for p in L.d["frames"].get("SKIN", {}).get("normal", {}).get("parts", [])], flush=True)
    for cid in ("CORE_EX1_323", "ICC_830", "ICC_833", "DAL_010"):
        try:
            if cid not in by: print("NO", cid); continue
            art = L.upload(np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{cid}.jpg"))).convert("RGBA"))[::-1])
            a = L.about(by[cid], art); print("ABOUT", cid, by[cid]["name"], by[cid].get("type"), a["kind"], a["has"], by[cid].get("text"), by[cid].get("armor"), by[cid].get("heroPowerDbfId"), flush=True)
            L.frame(a); L.texts(a); web(f"c-{cid}", Image.fromarray(L.shot()), quality=90)
            a["kind"] = "SKIN"; a["texts"] = {}; a["has"] = {"no gem"}; L.frame(a); web(f"h-{cid}", Image.fromarray(L.shot()), quality=90)
        except Exception: print("FAILED", cid); traceback.print_exc(limit=4, file=sys.stdout)
