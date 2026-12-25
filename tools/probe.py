"""Scratch: which way round models are, and what timelines hold."""
import json, traceback, collections, io
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_draw import Painter as Models
from dia_all import every
from dia_line import Line
from match import get
D = Dia(); found = every(D); M = Models(D, 384); kinds, keys, types = (collections.Counter() for _ in range(3)); shown = set()
for card in sorted(found):
    if card.startswith("HERO"): continue
    try:
        L = Line(D, D.nodes(found[card]["guid"]))
        for c in L.changes:
            h = c["how"]; keys[(c["key"], h["entryType"])] += 1; k = [k for k in h if k not in ("key", "entryType")]; f = h.get("floatValue") or {}; types[(h["entryType"], f.get("type"))] += 1
            if (h["entryType"], f.get("type")) not in shown: shown.add((h["entryType"], f.get("type"))); print("MODIFIER", card, json.dumps(h)[:1800])
        for a in L.active: print("ACTIVE", card, a)
        print("LINE", card, "idle", L.idle, "length", L.length, "changes", [(c["on"], c["piece"], c["key"], round(c["from"], 2), round(c["for"], 2)) for c in L.changes][:9])
    except Exception: print("FAILED", card); traceback.print_exc()
print("KEYS", keys.most_common(60)); print("TYPES", types)
rows = []
for card in ("FP1_030", "TIME_609", "AV_100", "SW_081", "RLK_593", "BE_557", "EX1_298", "DEEP_020", "CORE_LOE_011", "TOY_357", "WW_379", "CFM_637"):
    try:
        T = M.things(D.nodes(found[card]["guid"])); im = M.draw(T, .5, clear=(.3, .3, .3, 1)); art = Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{card}.jpg"))).convert("RGB").resize((384, 384)); rows.append(np.vstack([np.asarray(Image.fromarray(im).convert("RGB")), np.asarray(art)]))
    except Exception: print("FAILED", card); traceback.print_exc()
shot("sides", Image.fromarray(np.vstack([np.hstack(rows[:6]), np.hstack(rows[6:12])])), 72)
