"""Scratch: fit the two lines of a minion's kinds."""
from whole import *
import itertools
w = Whole(); C = w.C; random.seed(8); acc = collections.defaultdict(list)
nums = [n for n in w.lib if n in w.hsj and w.hsj[n]["type"] == "MINION" and len(w.hsj[n].get("races", [])) == 2]; random.shuffle(nums); T0 = C.frames["Ally"]["texts"]["kinds"]; n_ = 0
for num in nums:
    c = w.hsj[num]
    try: o = w.theirs(num)
    except Exception: continue
    if (*o.shape[:2], False) not in STARTS: continue
    s = "\n".join(KINDS.get(x, x.title()) for x in c["races"]); base = w.draw(c, C.white, text=False).copy(); b0 = over(Image.fromarray(base)).astype(np.float32); H, W = o.shape[:2]; y, x = slice(int(H * .84), int(H * .98)), slice(int(W * .25), int(W * .75)); theirs = o[y, x].astype(np.float32).sum(2); t = theirs - theirs.mean(); res = {}
    for share, sp, dz in itertools.product(np.arange(.88, .97, .02), np.arange(.62, .9, .04), (-.02, -.015, -.01, -.005, 0)):
        q = dict(T0); q.pop("smallest", None); q["size"] = T0["size"] * share; q["lines"] = sp; at = list(q["at"]); at[11] += dz; q["at"] = at; C.frames["Ally"]["texts"]["kinds"] = q
        C.fbo.use(); C.fbo.clear(0, 0, 0, 0); C.texts("Ally", {"kinds": s}, set(), {"kinds": .075}); im = C.shot().astype(np.float32); a = im[..., 3:] / 255; full = im[..., :3] + b0 * (1 - a); full = np.dstack([full, np.full(full.shape[:2], 255)]).clip(0, 255).astype(np.uint8)
        back, _ = w.compare(o, full); m = back[y, x].astype(np.float32).sum(2); m -= m.mean(); res[round(float(share), 2), round(float(sp), 2), dz] = float((m * t).sum() / np.sqrt((m * m).sum() * (t * t).sum()))
    C.frames["Ally"]["texts"]["kinds"] = T0; b = max(res, key=res.get)
    if res[b] < .8: continue
    n_ += 1; print("FIT2", c["name"], b, round(res[b], 4))
    for k, v in res.items(): acc[k].append(v)
    if n_ >= 6: break
for k in sorted(acc, key=lambda k: -np.mean(acc[k]))[:8]: print("BEST2", k, round(float(np.mean(acc[k])), 4))
