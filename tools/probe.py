"""Scratch: how the dust would look around a card on its page."""
import json, subprocess, sys
import cv2, numpy as np
from PIL import Image
from dia import shot
from dust import Dust, KINDS
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
from like import Like
game = Game(); reader = Reader(game); parts = Parts(game, reader)
def texture(name, place):
    import UnityPy
    f = parts.file(name); im = f._things[place].read().image; return np.asarray(im.convert("RGBA")).astype(np.float32) / 255
A = texture("essential_base_global-texture-2.unity3d", -4073542940747119063); B = texture("initial_base_global-41caf0cf-texture-1.unity3d", -7618805132969480147); print("TEXTURES", A.shape, B.shape, "rgb mean", A[..., :3].mean((0, 1)).round(2), "a", A[..., 3].mean().round(2), B[..., :3].mean((0, 1)).round(2), B[..., 3].mean().round(2))
chess = lambda t: (t[..., :3] * t[..., 3:] + np.array((.2, .3, .6)) * (1 - t[..., 3:])); shot("sprites", Image.fromarray((np.hstack([cv2.resize(chess(t), (300, 300)) for t in (A, B)]) * 255).astype(np.uint8)))
L = Like(path="/tmp/cache/game-frames-d.json"); by = {c["id"]: c for c in L.hsj.values()}
def card(cid):
    a = L.about(by[cid], L.art(cid)); L.frame(a, "normal"); L.texts(a, "normal"); return L.shot().astype(np.float32) / 255
W, H = 412, 560; unit = 270 / 2.42; center = (206, 236); bw = L.size[0] / 2.8 * 2.42 * (270 / 2.42) / (L.size[0] / 2.8 * 2.42) / 270
def put(page, c):
    """the reference picture shows 2.8 units across from -1.35, and 3.85 up from -1.75"""
    w, h = int(2.8 * unit), int(3.85 * unit); im = cv2.resize(c, (w, h), interpolation=cv2.INTER_AREA); x, y = int(center[0] - 1.35 * unit), int(center[1] - 2.1 * unit + .1 * unit); x0, y0 = max(x, 0), max(y, 0); p = im[y0 - y:, x0 - x:]; p = p[:H - y0, :W - x0]; t = page[y0:y0 + p.shape[0], x0:x0 + p.shape[1]]; t[:] = t * (1 - p[..., 3:]) + p[..., :3]
LIGHT, DARK = np.array((246, 230, 196)) / 255, np.array((30, 20, 18)) / 255
for title, kind, cid, tex, spread, far, scale, tint in (("normal", "normal", "CS2_120", A, (.85, 1.3), .7, .6, None), ("medium", "medium", "FP1_030", A, (.85, 1.3), 1, .8, None), ("large", "large", "EX1_562", B, (.85, 1.3), .45, .8, (.8, .75, .68, .549)), ("largeA", "large", "EX1_562", A, (.85, 1.3), .45, .8, (.8, .73, .65, .549))):
    c = card(cid); rows = []; KINDS[kind]["tiles"] = 2 if tex is A else 1
    for base in (LIGHT, DARK):
        d = Dust(kind, tex, spread); row = []; now = 0
        for at in (.03, .1, .2, .35, .6, .9, 1.3):
            while now < at - 1e-6: d.step(1 / 60, far); now += 1 / 60
            page = np.ones((H, W, 3), np.float32) * base.astype(np.float32); d.draw(page, center, unit, scale=scale, tint=tint); put(page, c); row.append(cv2.resize(page, (W // 2, H // 2), interpolation=cv2.INTER_AREA))
        rows.append(np.hstack(row))
    shot("dust-" + title, Image.fromarray((np.clip(np.vstack(rows), 0, 1) * 255).astype(np.uint8)), 80)
