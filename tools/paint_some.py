"""Scratch: paints some entrances in a process of its own: paint_some.py <frames> <card>..."""
import faulthandler, json, pathlib, sys, traceback
import numpy as np
from PIL import Image, ImageDraw
import entr_like
faulthandler.enable(); OUT = pathlib.Path("/tmp/entr_all"); frames = int(sys.argv[1]); s = entr_like.Shower(size=(170, 196), wide=8.0); about = json.loads((OUT / "about.json").read_text())
for c in sys.argv[2:]:
    print("PAINT", c, flush=True)
    try:
        look = OUT / f"{c}-token.npy"; look = np.load(look) if look.exists() else None
        fr = s.frames(OUT / f"{c}.json", str(OUT / f"{c}-played"), token=look); row = Image.new("RGB", (170 * frames, 196)); d = ImageDraw.Draw(row)
        for i, (t, im) in enumerate(fr): row.paste(im, (i * 170, 0)); d.text((i * 170 + 3, 2), f"{t:.1f}", (255, 255, 255))
        H, W = s.raw[0].shape[:2]; y, x = np.indices((H, W)); away = (abs(x / W - .5) > .17) | (abs(y / H - .5) > .2); m = lambda k: round(100 * float(k[away].mean()))
        late, early = s.raw[-1], s.raw; print("MEASURE", c, "late", m(late[..., 3] > .25), "black", max(m((f[..., 3] > .7) & (f[..., :3].max(2) < .07)) for f in early), "white", max(m(f[..., :3].min(2) > .95) for f in early), "most", max(m(f[..., 3] > .5) for f in early), "last", round(fr[-1][0], 2), flush=True)
        d.text((3, 182), f"{c} {about[c]['name'][:40]} lands {about[c]['lands']}", (255, 255, 255)); row.save(OUT / f"{c}-row.png")
    except Exception: traceback.print_exc()
