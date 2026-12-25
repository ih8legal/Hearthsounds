"""Scratch: a few cards from close by."""
import json, os, pathlib, subprocess, sys, traceback
import numpy as np
from PIL import Image
from dia import shot
from like import Like
from model_like import Show
if not os.path.exists("/tmp/cache/game-frames-d.json"): subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-d.json"], check=True)
subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True)
L = Like(path="/tmp/cache/game-frames-d.json"); S = Show("/tmp/cache/diamonds-list.json", L.gl); by = {c["id"]: c for c in L.hsj.values()}
def card_at(card, at, sec=None):
    m = S.d["models"][S.d["cards"][card]]; a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = S.draw(m, at, at if sec is None else sec); a["backdrop"] = (*m["backdrop"], 1.)
    for k in ("plane", "wall"):
        if k in m: a[k] = L.own(S.points(m[k]))
    L.frame(a, "diamond"); L.texts(a, "diamond"); im = Image.new("RGBA", L.size, (246, 230, 196, 255)); im.alpha_composite(Image.fromarray(L.shot())); return im.convert("RGB")
rows = []
for card, times in (("BE_790", (0.5, 6.6, 7.0, 7.4, 7.8, 8.4)), ("BAR_048", (0.4, 1.2, 2., 2.8, 3.6, 4.4)), ("TIME_103", (0.5, 6.6, 7.0, 7.4, 7.8, 8.4)), ("ULD_003", (0.5, 3., 6., 7., 8., 10.)), ("SCH_351", (0.5, 3., 6., 7., 8., 10.))):
    try: rows.append(np.hstack([np.asarray(card_at(card, t).crop((0, 0, 840, 700)).resize((360, 300), Image.LANCZOS)) for t in times]))
    except Exception: print("FAILED", card); traceback.print_exc(limit=4)
shot("near", Image.fromarray(np.vstack(rows)), 82)
for card in ("BE_790", "TIME_103", "SCH_351"):
    m = S.d["models"][S.d["cards"][card]]; print("CARD", card, m["length"], m.get("idle"), m["recordings"])
    for t in m["things"]: print("  THING", json.dumps({k: v for k, v in t.items() if k != "at"})[:420], "AT", str(t["at"])[:120])
