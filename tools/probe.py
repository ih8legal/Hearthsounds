"""Scratch: the models that looked wrong, again, and what is special about them."""
import json, traceback, sys
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_draw import Painter as Models
from dia_all import every
from dia_line import Line
D = Dia(); found = every(D); M = Models(D, 320); tiles = []
def over(im): a = im[..., 3:].astype(float) / 255; return np.clip(im[..., :3] + (1 - a) * np.array((120, 120, 130)), 0, 255).astype(np.uint8)
ids = "FP1_030 TSC_908 TSC_087 DMF_188 REV_934 BAR_048 SW_448 EX1_298 BE_004 EDR_493 TOY_607 JAM_036 END_006 TIME_013 LOE_011 CORE_LOE_011 REV_022 ULD_003 CFM_637 YOG_516".split()
for card in ids:
    if card not in found: print("NONE", card); continue
    try:
        d = found[card]; print("CARD", card, json.dumps({k: v for k, v in d.items()})[:900]); nodes = D.nodes(d["guid"]); T = M.things(nodes); L = Line(D, nodes)
        for t in T:
            q = t["mat"]; s = q["shader"]; print("  THING", t["node"]["name"], t["sub"], "on", t["node"]["on"], "queue", t["queue"], "order", t["node"].get("order"), q["name"], s["name"], "keys", q["keys"], "tex", {k: (D.tex(v[0])["name"], D.tex(v[0])["size"], [round(x, 3) for x in v[1] + v[2]]) for k, v in q["tex"].items()}, "f", {k: round(v, 3) for k, v in q["f"].items() if v not in (0, 1)}, "c", {k: [round(x, 2) for x in v] for k, v in q["c"].items() if v not in ([1, 1, 1, 1], [0, 0, 0, 0])}, "box", (t["node"]["m"] @ np.c_[t["mesh"]["pos"], np.ones(t["mesh"]["n"])].T).T[:, :3].min(0).round(2).tolist(), (t["node"]["m"] @ np.c_[t["mesh"]["pos"], np.ones(t["mesh"]["n"])].T).T[:, :3].max(0).round(2).tolist())
        print("  LINE idle", L.idle, "length", L.length, [(c["on"], c["piece"], c["key"], round(c["from"], 2), round(c["for"], 2)) for c in L.changes][:12])
        tiles.append((card, np.vstack([over(M.draw(T, s, line=L)) for s in (.5, 7.4)])))
    except Exception: print("FAILED", card); traceback.print_exc(); tiles.append((card, np.zeros((640, 320, 3), np.uint8)))
for i in range(0, len(tiles), 7): print("ROW", i // 7, [c for c, _ in tiles[i:i + 7]]); shot(f"odd{i // 7:02}", Image.fromarray(np.hstack([t for _, t in tiles[i:i + 7]])), 82)
