"""Scratch: what a few looks have to look like, for the app's test on the emulator."""
import base64, io, json, math
import numpy as np
from PIL import Image
from game_files import fetch
from sound_places import span, take
src = open("tools/probe.py").read()
art = json.load(open("game-art.json")); T = art["textures"]
exec(src[src.index("def dxt("):src.index("size = 200")])
PICKS = [('EX1_298', 'golden'), ('BE_012', 'golden'), ('BE_012', 'signature'), ('UNG_108', 'golden'), ('BOT_283', 'golden'), ('KAR_037', 'golden'), ('BOT_422', 'golden'), ('TOY_524', 'signature'), ('RLK_029', 'signature'), ('HERO_02ba', 'golden'), ('CS2_023', 'golden')]
SIDE = 256
y, x = np.mgrid[0:SIDE, 0:SIDE]
uv = np.stack([(x + .5) / SIDE, 1 - (y + .5) / SIDE], -1)
def digits(a):
    light = a @ np.array([.5, .3, .2])
    cells = light.reshape(8, SIDE // 8, 8, SIDE // 8).mean((1, 3))
    return "".join("0123456789abcdefghijklmnopqrstuvwxyz"[int(math.floor(v * 35 + .5))] for v in cells.ravel())
rows = []
for c, v in PICKS:
    l = art["cards"][c][v]; assert "area" not in l
    frames = [draw(l, uv, t)[..., :3] for t in (1.0, 7.3)]
    print("KNOWN", json.dumps([c, v, [digits(f) for f in frames], digits(sample(l["main"], uv)[..., :3])])); print("SPREAD", c, v, [round(float(np.abs(f - sample(l["main"], uv)[..., :3]).mean()), 3) for f in frames])
    rows.append(np.concatenate(frames, 1))
rows += [np.zeros_like(rows[0])] * (-len(rows) % 2)
grid = np.concatenate([np.concatenate(rows[j:j + 2], 1) for j in range(0, len(rows), 2)], 0)
image = Image.fromarray((np.clip(grid, 0, 1) * 255).astype(np.uint8)); data = io.BytesIO(); image.save(data, "JPEG", quality=80)
text = base64.b64encode(data.getvalue()).decode()
print("SHOT-BEGIN known")
for i in range(0, len(text), 2000): print(text[i:i + 2000])
print("SHOT-END", flush=True)
