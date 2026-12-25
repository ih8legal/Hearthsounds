"""Scratch: first pictures of diamond models."""
import json, traceback, collections
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_draw import Painter
from dia_all import every
D = Dia(); P = Painter(D); found = every(D); print("FOUND", len(found), json.dumps(found["TIME_609"]), json.dumps(found["AV_100"])); print("IDS", " ".join(sorted(found)))
for card in ("AV_100", "BE_557", "TIME_609"):
    try:
        T = P.things(D.nodes(found[card]["guid"])); print("ORDER", card, [(t["queue"], t["node"]["name"][:18], t["sub"], t["mat"]["shader"]["name"], t["mat"]["shader"]["passes"][0]["blend"][:2], t["mat"]["shader"]["passes"][0]["zwrite"], t["mat"]["shader"]["passes"][0]["cull"]) for t in T])
        va = next(t["node"]["va"] for t in T if t["node"].get("va")); print("VA", {k: va[k] for k in ("AnimationSpeed", "VertexCount", "RecordedFrameCount", "OriginalFrameCount", "OriginalFPS", "AnimationData")})
        ims = []
        for mask in ("0.", "c.a", "1."):
            P.fxmask = mask; ims.append(P.draw(T, 0.5, clear=(.2, .2, .2, 1)))
        ims += [P.draw(T, s, clear=(.2, .2, .2, 1)) for s in (2., 4.)]; ims.append(P.draw(T, .5, clear=(.2, .2, .2, 1), keep=lambda t: t["mat"]["shader"]["name"] != "VAT/Depth_Mask"))
        shot(card, Image.fromarray(np.vstack([np.hstack(ims[:3]), np.hstack(ims[3:])])).convert("RGB"), 80)
    except Exception: traceback.print_exc()
