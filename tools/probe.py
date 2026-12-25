"""Scratch: some texts on Blizzard's own pictures."""
import base64, io, json
import cv2, numpy as np
from PIL import Image
from match import get, library, over
def shot(name, image, quality=85):
    b = io.BytesIO(); image.convert("RGB").save(b, "JPEG", quality=quality); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
lib = library(); want = ["Aegwynn, the Guardian", "Ursoc", "Mindflayer Kaahrj", "Lightray", "Falric", "Slagmaw the Slumbering", "Spider Bomb", "Fencing Coach"]
out = []
for w in want:
    c = next(c for c in lib.values() if c["name"] == w); o = over(Image.open(io.BytesIO(get(c["image"])))); H, W = o.shape[:2]; print(w, o.shape, c["text"]); out.append(cv2.resize(o[int(H * .6):int(H * .97)], (505, 258)))
shot("texts", Image.fromarray(np.vstack([np.hstack(out[i:i + 4]) for i in (0, 4)])))
