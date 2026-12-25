"""Scratch: a card in three pictures, one behind the other, against the card in one go."""
import json, os, pathlib, subprocess, sys, traceback
import numpy as np
from PIL import Image
from dia import shot
from like import Like
from model_like import Show
subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-d.json"], check=True)
subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True)
L = Like(path="/tmp/cache/game-frames-d.json"); S = Show("/tmp/cache/diamonds-list.json", L.gl); by = {c["id"]: c for c in L.hsj.values()}
f = L.d["frames"]["MINION"]["diamond"]
for p in f["parts"]:
    m = L.d["meshes"][p["mesh"]] if p["mesh"] >= 0 else None
    if m: piece, start, count, each = m["points"]; raw = np.frombuffer(L.piece(piece), np.uint8)[start:start + count * each].reshape(count, each)[:, :12].copy().view("<f4"); at = np.array(p["at"]).reshape(3, 4); w = raw @ at[:, :3].T + at[:, 3]; print("PART", p["paint"], p.get("use"), p.get("only"), "tex", [t and t[0] for t in p["textures"]], "col", p["colors"], "y", w[:, 1].min().round(3), w[:, 1].max().round(3), "x", w[:, 0].min().round(2), w[:, 0].max().round(2), "z", w[:, 2].min().round(2), w[:, 2].max().round(2))
def layers(card, at):
    m = S.d["models"][S.d["cards"][card]]; a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = S.draw(m, at, at); a["backdrop"] = (*m["backdrop"], 1.)
    for k in ("plane", "wall"):
        if k in m: a[k] = L.own(S.points(m[k]))
    L.frame(a, "diamond"); L.texts(a, "diamond"); whole = L.shot().astype(float); out = []
    behind = {**a, "model": None}; L.frame(behind, "diamond"); out.append(L.shot().astype(float))
    L.fbo.use(); L.fbo.clear(0, 0, 0, 0); part = next(p for p in f["parts"] if "model" in p.get("use", ())); L.gl.disable(L.gl.DEPTH_TEST); L.set(view=L.view); L.model(part, a["model"], a.get("plane")); L.gl.enable(L.gl.DEPTH_TEST); out.append(L.shot().astype(float))
    front = {**behind, "open": True}; L.frame(front, "diamond"); L.texts(front, "diamond"); out.append(L.shot().astype(float))
    over = lambda below, top: top + below * (1 - top[..., 3:] / 255)
    return whole, over(over(out[0], out[1]), out[2]), out
rows = []
for card in ("AV_143", "TIME_609", "FP1_030", "DMF_188"):
    whole, three, parts = layers(card, 7.4); d = np.abs(whole - three).max(2); print("DIFFER", card, "mean", d.mean().round(3), "over 24", int((d > 24).sum())); show = lambda x: np.asarray(Image.fromarray(np.clip(x, 0, 255).astype(np.uint8)).resize((300, 412))); bg = np.array((120, 160, 120, 255.)); on = lambda x: x + bg * (1 - x[..., 3:] / 255)
    rows.append(np.hstack([show(on(x)[..., :3]) for x in (whole, three, *parts)] + [show(np.repeat(d[..., None] * 4, 3, 2))]))
shot("three", Image.fromarray(np.vstack(rows)), 80)
