"""Scratch: lays a drawing over Blizzard's own picture of the same card and measures the difference."""
import io, json, pathlib, pickle, urllib.request
import cv2, numpy as np
from PIL import Image
UA = "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"
FOLDER = pathlib.Path("/tmp/cache/web"); FOLDER.mkdir(parents=True, exist_ok=True)
def get(url):
    import hashlib
    f = FOLDER / hashlib.sha1(url.encode()).hexdigest()
    if not f.exists(): f.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read())
    return f.read_bytes()
def library():
    f = FOLDER / "library.json"
    if not f.exists():
        rows = []
        for n in range(1, 34): rows += json.loads(get(f"https://hearthstone.blizzard.com/en-us/api/cards?locale=en_US&page={n}&pageSize=200&gameMode=constructed"))["cards"]
        f.write_text(json.dumps(rows))
    return {c["id"]: c for c in json.loads(f.read_text())}
def over(im, c=(246, 230, 196)):
    im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, (*c, 255)); bg.alpha_composite(im); return np.asarray(bg.convert("RGB"))
def align(mine, theirs, start, motion=cv2.MOTION_AFFINE):
    """The transform from their pixels to mine. `start` is (scale, x, y)."""
    s, x, y = start; m = np.array([[s, 0, x], [0, s, y]], np.float32)
    if motion == cv2.MOTION_HOMOGRAPHY: m = np.vstack([m, [0, 0, 1]]).astype(np.float32)
    a, b = (cv2.GaussianBlur(cv2.cvtColor(i, cv2.COLOR_RGB2GRAY), (0, 0), 2).astype(np.float32) for i in (theirs, mine))
    cc, m = cv2.findTransformECC(a, b, m, motion, (3, 300, 1e-6), None, 5); return cc, m
