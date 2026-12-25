"""Scratch: how masks are used, and a black shape."""
import collections, json, os, subprocess, sys
if not os.path.exists("/tmp/cache/diamonds-list.json"): subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True)
d = json.load(open("/tmp/cache/diamonds-list.json")); by = {i: c for c, i in d["cards"].items()}; use = collections.defaultdict(list)
for i, m in enumerate(d["models"]):
    for t in m["things"]:
        p = t["paint"]
        if "mask" in p and "effect" not in p: use[str(t.get("blend")), bool(p["mask"].get("whole"))].append(by[i])
for k, v in use.items(): print("MASK", k, len(v), sorted(set(v)))
m = d["models"][d["cards"]["BE_790"]]
for t in m["things"]: print("THING", json.dumps({k: v for k, v in t.items() if k != "at"})[:700])
m = d["models"][d["cards"]["BE_259"]]; print("ISISET", {k: v for k, v in m.items() if k != "things"}, d["meshes"][m["plane"]])
from app_like import CACHE
import numpy as np
from model_like import Show
import moderngl
S = Show("/tmp/cache/diamonds-list.json", moderngl.create_standalone_context(backend="egl"), 64); q = S.points(m["plane"]); print("PLANE", [[round(float(x), 3) for x in (*a, *b)] for a, b in zip(q["pos"], q["uv"])])
