"""Scratch: the models that fall apart."""
import json, traceback
import numpy as np
from dia import Dia
from dia_all import every
D = Dia(); found = every(D); np.set_printoptions(precision=4, suppress=True, linewidth=200)
def edges(m): t = np.concatenate(m["subs"]).reshape(-1, 3); return np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
def decode(td, N, F, start, second, idx, W=1024):
    A, B = td[start:].reshape(-1, 4)[:N * F], td[second:].reshape(-1, 4)[:N * F]
    if len(A) < N * F or len(B) < N * F: return None
    A, B = A.reshape(F, N, 4), B.reshape(F, N, 4); dec = lambda p, i: (p[..., i] + p[..., i + 1] / 255) / 255
    d = np.stack([dec(A, 0), dec(A, 2), dec(B, 0)], 2) - .5; n = np.round(dec(B, 2) * 255); d = d * (n * .02 - .02)[..., None]; return d[:, np.clip(idx, 0, N - 1)][..., (0, 2, 1)] * np.array((-1, 1, 1)), n
def torn(m, d): e = edges(m); L = np.linalg.norm(m["pos"][e[:, 0]] - m["pos"][e[:, 1]], axis=1); fs = d[:: max(len(d) // 8, 1)]; P = m["pos"] + fs; L2 = np.linalg.norm(P[:, e[:, 0]] - P[:, e[:, 1]], axis=2); return float(np.median(np.abs(L2 - L).mean(1) / L.mean()))
for card in sorted(found):
    if card.startswith("HERO"): continue
    try:
        for n in D.nodes(found[card]["guid"]):
            if not n.get("va"): continue
            va = n["va"]; m = D.mesh(n["mesh"]); tx = D.tex(D.parts.follow(n["file"], va["AnimationTexture"])); td = tx["image"].astype(np.float32); N, F = va["VertexCount"], va["RecordedFrameCount"]; W, H = tx["size"]; rows = -(-N * F // W); u = m["uv2"]; idx = np.round(u[:, 0] * N - .5).astype(int)
            r = decode(td, N, F, 0, rows + 1, idx); t = torn(m, r[0]) if r else None; real = len(np.unique(np.round(u[:, 0], 6)))
            line = f"{card} N {N} F {F} O {va['OriginalFrameCount']} tex {W}x{H} fmt {tx['format']} rows {rows} points {m['n']} idx {idx.min()}..{idx.max()} unique {real} uv2y {u[:, 1].min():.4f}..{u[:, 1].max():.4f} torn {t if t is None else round(t, 3)}"
            if t is None or t > .35 or idx.max() >= N:
                step = np.unique(np.diff(np.unique(np.round(u[:, 0], 7)))); print("ODD", line, "steps", (1 / step[:4]).round(2), "first", u[:4].tolist())
                same = [y for y in range(H) if (td[y] == td[y, 0]).all()]; print("  even rows", same[:12], len(same)); best = []
                for N2 in {N, real, round(1 / step.min()) if len(step) else N, N + 1, N - 1, m["n"]}:
                    i2 = np.round(u[:, 0] * N2 - .5).astype(int); r2 = -(-N2 * F // W)
                    for s2 in range(r2 - 1, r2 + 4):
                        for F2 in (F,):
                            q = decode(td, N2, F2, 0, s2, i2)
                            if q: best.append((round(torn(m, q[0]), 3), N2, s2 - r2, "levels", np.unique(q[1])[:8].tolist()))
                for b in sorted(best)[:5]: print("  TRY", b)
            else: print("FINE", line)
    except Exception: print("FAILED", card); traceback.print_exc()
