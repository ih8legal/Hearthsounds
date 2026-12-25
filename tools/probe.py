"""Scratch: first pictures of diamond models."""
import json, traceback
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_draw import Painter
D = Dia(); P = Painter(D); names = {}
from card_links import *
defs = {}
import card_links, inspect
print("LINKS", [n for n in dir(card_links) if not n.startswith("_")])
def models():
    """card id -> guid of its diamond model, from the card definitions"""
    out = {}
    for cid, thing in D.parts.cards.items():
        pass
    return out
print("CARDS", type(D.parts.cards).__name__, list(D.parts.cards.items())[:2] if isinstance(D.parts.cards, dict) else list(D.parts.cards)[:2])
for card, guid in {"AV_100": "ddd71056be113ec44bf77e7a685f6dfb", "BE_557": "afc994f689176e942b79cc871c030493", "TIME_609": "e92eb181fe234ef43a1589391e183e6a"}.items():
    try:
        T = P.things(D.nodes(guid)); print("ORDER", card, [(t["queue"], t["node"]["name"][:18], t["sub"], t["mat"]["shader"]["name"], t["mat"]["shader"]["passes"][0]["blend"][:2], t["mat"]["shader"]["passes"][0]["zwrite"], t["mat"]["shader"]["passes"][0]["cull"]) for t in T])
        va = next(t["node"]["va"] for t in T if t["node"].get("va")); print("VA", {k: va[k] for k in ("AnimationSpeed", "VertexCount", "RecordedFrameCount", "OriginalFrameCount", "OriginalFPS", "AnimationData")})
        ims = []
        for mask in ("0.", "c.a", "1."):
            P.fxmask = mask; ims.append(P.draw(T, 0.5, clear=(.2, .2, .2, 1)))
        ims += [P.draw(T, s, clear=(.2, .2, .2, 1)) for s in (2., 4.)]; ims.append(P.draw(T, .5, clear=(.2, .2, .2, 1), keep=lambda t: "Mask" not in t["mat"]["shader"]["name"] or "Effect" in t["mat"]["shader"]["name"]))
        shot(card, Image.fromarray(np.vstack([np.hstack(ims[:3]), np.hstack(ims[3:])])).convert("RGB"), 80)
    except Exception: traceback.print_exc()
