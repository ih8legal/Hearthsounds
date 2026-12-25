"""Scratch: why some models are in another place now."""
import json, os, subprocess, sys
if not os.path.exists("/tmp/cache/diamonds-list.json"): subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True)
import numpy as np
from dia import Dia, movement
from dia_all import every
from dia_draw import Painter as Models
from model_like import Show
np.set_printoptions(precision=4, suppress=True, linewidth=180)
D = Dia(); found = every(D); M = Models(D, 64); S = Show("/tmp/cache/diamonds-list.json", M.gl, 64)
for card in ("GIL_820", "TIME_609"):
    n = next(n for n in D.nodes(found[card]["guid"]) if n.get("va")); mesh = D.mesh(n["mesh"]); m = S.d["models"][S.d["cards"][card]]; th = next(t for t in m["things"] if "recording" in t); row = S.d["meshes"][th["mesh"]]; print("CARD", card, "row", row, "tex", S.d["textures"][m["recordings"][0]["texture"]][:6], m["recordings"])
    print("  at", np.array(th["at"]).reshape(3, 4).tolist()); print("  old", n["m"][:3].round(4).tolist())
    piece, start, size, count = row["points"]; raw = np.frombuffer(S.piece(piece), np.uint8)[start:start + size]; get = lambda k, d: raw[row[k][0] + np.arange(count)[:, None] * row[k][2] + np.arange(d * row[k][1])[None]].copy().view("<f4" if row[k][1] == 4 else "<f2").astype("f8")
    print("  points differ", np.abs(get("at", 3) - mesh["pos"]).max(), "uv", np.abs(get("uv", 2) - mesh["uv"]).max(), "num", np.abs(get("number", 1)[:, 0] - mesh["num"][:, 0]).max(), "count", count, mesh["n"])
    va = n["va"]; tex = D.tex(D.parts.follow(n["file"], va["AnimationTexture"])); file, w, h, kind, *_ , = S.d["textures"][m["recordings"][0]["texture"]]; row_ = S.d["textures"][m["recordings"][0]["texture"]]; px = np.frombuffer(S.fetch(row_[0], row_[6:]), np.uint8); print("  tex", tex["name"], tex["size"], tex["format"], "list", w, h, kind, len(px)); px = px.reshape(h, w, -1)[::-1]; print("  pixels differ", np.abs(px.astype(int)[..., :4] - tex["image"]).max(axis=(0, 1)) if px.shape == tex["image"].shape else px.shape)
    N, F = va["VertexCount"], va["RecordedFrameCount"]; num = get("number", 1)[:, 0]; idx = np.clip((num * N).astype(int), 0, N - 1); old = np.clip(np.round(mesh["num"][:, 0] * N - .5).astype(int), 0, N - 1); print("  numbers differ", (idx != old).sum(), (idx - old).min(), (idx - old).max(), "F", F, "N", N)
