"""Scratch: minions with two kinds up close."""
from whole import *
w = Whole(); C = w.C; random.seed(8); out = []
nums = [n for n in w.lib if n in w.hsj and w.hsj[n]["type"] == "MINION" and len(w.hsj[n].get("races", [])) == 2]; random.shuffle(nums)
T = C.frames["Ally"]["texts"]["kinds"]; T["size"] *= .92; T.pop("smallest", None)
print("KINDS", T)
for num in nums[:14]:
    c = w.hsj[num]
    try: o = w.theirs(num)
    except Exception: continue
    if (*o.shape[:2], False) not in STARTS: continue
    im = w.draw(c, w.art(c["id"])); back, diff = w.compare(o, im); H, W = o.shape[:2]; y, x = slice(int(H * .8), int(H * .99)), slice(int(W * .15), int(W * .85))
    out.append(cv2.resize(np.hstack([o[y, x], back[y, x], np.repeat(diff[y, x][..., None], 3, 2).astype(np.uint8)]), None, fx=1.5, fy=1.5))
    if len(out) == 8: break
h, wd = min(a.shape[0] for a in out), min(a.shape[1] for a in out); out = [cv2.resize(a, (wd, h)) for a in out]
shot("kinds", Image.fromarray(np.vstack([np.hstack(out[i:i + 2]) for i in range(0, len(out) // 2 * 2, 2)])))
