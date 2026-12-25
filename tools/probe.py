"""Scratch: how diamond models are put together."""
import json, sys, collections
import numpy as np
from dia import Dia, shot, movement
np.set_printoptions(precision=4, suppress=True, linewidth=220)
D = Dia(); models = json.load(open("tools/models.json")) if __import__("os").path.exists("tools/models.json") else {}
r3 = lambda a: np.round(np.asarray(a, float), 3).tolist()
name, root = D.parts.numbered("5fdbef3fa7e0c05419050d01202a85d3")
for n in D.walk(name, root):
    if "PortraitFrame" in n["name"]:
        m = D.mesh(n["mesh"]); w = (n["m"] @ np.c_[m["pos"], np.ones(m["n"])].T).T[:, :3]; print("RTT", n["name"], m["n"], "local m", r3(n["m"]))
        A = np.c_[m["uv"], np.ones(m["n"])]; s, res, *_ = np.linalg.lstsq(A, w, rcond=None); print("  uv->card", r3(s.T), "off", np.abs(A @ s - w).max(0), "uv", m["uv"].min(0), m["uv"].max(0), "pos", w.min(0), w.max(0))
        print("  edge", [(*r3(p), *r3(u)) for p, u in zip(w[:, ::2], m["uv"])])
for card, guid in {"AV_100": "ddd71056be113ec44bf77e7a685f6dfb", "BE_557": "afc994f689176e942b79cc871c030493", "TIME_609": "e92eb181fe234ef43a1589391e183e6a"}.items():
    print("MODEL", card)
    for n in D.nodes(guid):
        line = "  " * n["depth"] + n["name"] + ("" if n["on"] else " (off)") + f" {n['kinds'][1:]}"
        if n.get("mesh"):
            m = D.mesh(n["mesh"]); w = (n["m"] @ np.c_[m["pos"], np.ones(m["n"])].T).T[:, :3]; line += f" MESH {m['name']} {m['n']} has {m['has']} comp {m['comp']} shapes {m['shapes']} box {r3(w.min(0))} {r3(w.max(0))} order {n.get('order')} on {n.get('draw')}"
            for k, x in enumerate(n.get("mats", [])): q = D.mat(x); line += f"\n{'  ' * n['depth']}   [{k}] {len(m['subs'][k]) // 3 if k < len(m['subs']) else '-'} tris {q and (q['name'], q['shader']['name'], q['queue'])}"
        print("NODE", line)
        if "Mask" in n["name"] and n.get("mesh") and n["on"]: print("MASK", card, [r3(p) for p in w[:, (0, 2, 1)]][:80], len(m["subs"][0]) // 3)
for k, s in D._shader.items(): print("SHADER", s["name"], s["tags"], json.dumps(s["passes"]), json.dumps({a: b for a, b in s["defaults"].items()})[:1500])
