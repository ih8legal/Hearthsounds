import json, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
if __name__ == '__main__':
    subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/frames-new.json"], check=True, stdout=subprocess.DEVNULL)
    from app_like import Painter
    from dia import shot
    P = Painter.__new__(Painter); P.d = json.load(open("/tmp/frames-new.json")); P.tex, P.blobs, P.loaded = {}, {}, 0
    got = {}
    P.upload = lambda im, a, b: im
    names = {}
    for of, n in P.d["boards"].items(): names.setdefault(n, []).append(of or "classic")
    tiles = []
    for n, of in names.items():
        im = P.texture(n)
        flip = np.asarray(im)[::-1]
        crop = flip[57:443, 130:470, :3].astype(np.float32) / 255
        c = crop * 1.18 + .5 * (1 - 1.18); l = c @ np.array([.2126, .7152, .0722], np.float32); c = l[..., None] + (c - l[..., None]) * 1.12; c = np.clip(c * .9, 0, 1)
        out = Image.fromarray((c * 255).astype(np.uint8)); ImageDraw.Draw(out).text((8, 8), of[0], fill="white"); tiles.append(out)
        print("BOARD", of, flip.shape, (crop.mean((0, 1)) * 255).round().astype(int).tolist(), (c.mean((0, 1)) * 255).round().astype(int).tolist())
    w, h = 170, 193; sheet = Image.new("RGB", (w * 8, h * ((len(tiles) + 7) // 8)))
    for i, t in enumerate(tiles): sheet.paste(t.resize((w, h), Image.LANCZOS), (i % 8 * w, i // 8 * h))
    shot("boards-app", sheet)
