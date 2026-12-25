"""Scratch: all models with all paints, at rest and in their breakouts."""
import json, traceback, sys
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_draw import Painter as Models
from dia_all import every
from dia_line import Line
D = Dia(); found = every(D); M = Models(D, 320); ids = [c for c in sorted(found) if not c.startswith("HERO")]; tiles = []
back = lambda im: np.asarray(Image.alpha_composite(Image.new("RGBA", (320, 320), (120, 120, 130, 255)), Image.fromarray(np.where(im[..., 3:] > 0, im, im), "RGBA")).convert("RGB"))
def over(im): a = im[..., 3:].astype(float) / 255; return np.clip(im[..., :3] + (1 - a) * np.array((120, 120, 130)), 0, 255).astype(np.uint8)
for card in ids:
    try:
        nodes = D.nodes(found[card]["guid"]); T = M.things(nodes); L = Line(D, nodes); tiles.append((card, np.vstack([over(M.draw(T, s, line=L)) for s in (.5, 7.4)])))
    except Exception: print("FAILED", card); traceback.print_exc(); tiles.append((card, np.zeros((640, 320, 3), np.uint8)))
for i in range(0, len(tiles), 8): print("ROW", i // 8, [c for c, _ in tiles[i:i + 8]]); shot(f"all{i // 8:02}", Image.fromarray(np.hstack([t for _, t in tiles[i:i + 8]])), 80)
