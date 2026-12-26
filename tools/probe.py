import base64, io, re, sys, traceback
import numpy as np
from PIL import Image
def web(name, image, **more):
    b = io.BytesIO(); image.save(b, "WEBP", method=6, **more); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
if __name__ == '__main__':
    import cards as C, whole
    try:
        C.Cards.__init__.__defaults__ = ((1176, 1617), *C.Cards.__init__.__defaults__[1:]); W = whole.Whole()
        for cid in ("CORE_EX1_298", "ICC_314", "TTN_960", "WW_373", "DRG_026", "DMF_254", "CS2_029", "EX1_323", "CORE_EX1_323", "ICC_830", "CORE_EX1_543"):
            c = next((c for c in W.hsj.values() if c["id"] == cid), None)
            if not c: print("NO CARD", cid); continue
            im = W.draw(c, W.art(cid)); web(f"c-{cid}", Image.fromarray(im), quality=90)
    except Exception: traceback.print_exc(file=sys.stdout)
