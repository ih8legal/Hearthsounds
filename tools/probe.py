"""Scratch: the old way of drawing against the new one."""
import os, subprocess, sys
if not os.path.exists("/tmp/cache/diamonds-list.json"): subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True)
import json, traceback
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_all import every
from dia_line import Line
from dia_draw import Painter as Models
from model_like import Show
D = Dia(); found = every(D); M = Models(D, 384); S = Show("/tmp/cache/diamonds-list.json", M.gl, 384); rows = []
def over(im): a = im[..., 3:].astype(float) / 255; return np.clip(im[..., :3] + (1 - a) * np.array((120, 120, 130)), 0, 255).astype(np.uint8)
for card, at in (("CATA_470", 6.4), ("GIL_820", 1.), ("TTN_717", 7.4), ("TLC_463", 7.4), ("CORE_GIFT_01", 7.4), ("WORK_043", 7.4)):
    try:
        nodes = D.nodes(found[card]["guid"]); T = M.things(nodes); a = over(M.draw(T, at, line=Line(D, nodes))).copy(); m = S.d["models"][S.d["cards"][card]]; S.draw(m, at, at); b = over(S.picture()).copy(); rows.append(np.vstack([a, b])); print("CARD", card, "differ", round(float(np.abs(a.astype(int) - b).mean()), 2), "backdrop", m["backdrop"])
        n = next(n for n in nodes if n.get("va")); mesh = D.mesh(n["mesh"]); mv = next(t for t in T if t["move"] is not None)["move"]; print("   middle of all points", [(np.median(mv[f], axis=0) @ n["m"][:3, :3].T).round(3).tolist() for f in range(0, len(mv), max(len(mv) // 12, 1))]); print("   things", [(t["node"]["name"], t["sub"], t["mat"]["name"]) for t in T])
    except Exception: print("FAILED", card); traceback.print_exc()
shot("oldnew", Image.fromarray(np.hstack(rows)), 85)
