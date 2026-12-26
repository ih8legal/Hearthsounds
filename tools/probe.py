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
    for cid in ("CORE_EX1_298", "ICC_314", "TTN_960", "WW_373", "DRG_026", "DMF_254", "CS2_029", "CORE_EX1_323", "ICC_830", "CORE_EX1_543", "VAN_EX1_323"):
        try:
            art = L.upload(np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{cid}.jpg"))).convert("RGBA"))[::-1])
            a = L.about(by[cid], art); L.frame(a); L.texts(a); web(f"c-{cid}", Image.fromarray(L.shot()), quality=90); print("CARD", cid, by[cid]["name"], by[cid].get("type"), by[cid].get("set"), flush=True)
        except Exception: print("FAILED", cid); traceback.print_exc(limit=4, file=sys.stdout)
