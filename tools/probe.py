"""Scratch: the diamond frame."""
import json, subprocess, sys
import numpy as np
from dia import Dia, shot
D = Dia(); r = lambda a: np.round(np.asarray(a, float), 4).tolist()
name, root = D.parts.numbered("5fdbef3fa7e0c05419050d01202a85d3")
for n in D.walk(name, root):
    if n["name"] in ("PortraitFrame_RTT_mesh", "PortraitFrame_RTT_background"):
        m = D.mesh(n["mesh"]); w = (n["m"] @ np.c_[m["pos"], np.ones(m["n"])].T).T[:, :3]; print("MESHDUMP", n["name"], json.dumps({"at": r(w), "uv": r(m["uv"]), "tri": m["subs"][0].tolist()}))
    if "RTT" in n["name"] or "Prismatic" in n["name"] or n["name"] in ("Mesh", "ClassColor_Mesh", "Unique_Ally_Dragon"): print("AT", n["name"], n["on"], n.get("draw"), [D.mat(x)["name"] for x in n.get("mats", []) if x])
    if n.get("Animator"):
        print("ANIMATOR", n["name"], json.dumps(n["Animator"])[:600]); c = D.parts.follow(name, n["Animator"]["m_Controller"])
        if c: t = D.parts.tree(c); print("CONTROLLER", t["m_Name"], [D.parts.tree(D.parts.follow(c[0], x))["m_Name"] for x in t["m_AnimationClips"]])
subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames.json"], check=True)
d = json.load(open("/tmp/cache/game-frames.json")); f = d["frames"]["MINION"]["diamond"]
for p in f["parts"]: print("PART", json.dumps(p))
print("TEXTS", json.dumps({k: {a: b for a, b in v.items() if a in ("at", "size", "width", "height", "color", "outline")} for k, v in f["texts"].items()}))
