"""Scratch: draw cards from the list that game_art.py makes, the way the app will."""
import base64, collections, gzip, io, json, math, subprocess, sys, time
import numpy as np
from PIL import Image
from game_files import fetch
from sound_places import span, take

art = json.load(open("game-art.json"))
raw = json.dumps(art, separators=(",", ":")).encode()
print("SIZE", len(raw), "zipped", len(gzip.compress(raw)), "looks alone", len(gzip.compress(json.dumps(art["cards"], separators=(",", ":")).encode())))
T = art["textures"]
print("FORMATS", collections.Counter(t[3] for t in T), "EDGES", collections.Counter((t[4], t[5]) for t in T))
print("SIDES", collections.Counter((t[1], t[2]) for t in T).most_common(20))
print("STORED", sum(t[7] for t in T) / 1e6, "MB")
looks = [(c, v, l) for c, vs in art["cards"].items() for v, l in vs.items()]
def used(l):
    out = [l["main"], l.get("mask")] + [x for y in l.get("layers", l.get("effects", [])) for x in (y.get("texture"), y.get("flow"))]
    return {x for x in out if x is not None}
sizes = sorted(sum(T[x][7] for x in used(l)) for _, _, l in looks)
print("A LOOK NEEDS", [round(sizes[int(len(sizes) * q)] / 1e3) for q in (.05, .25, .5, .75, .95, .999)], "KB; textures", collections.Counter(len(used(l)) for _, _, l in looks))
print("KINDS", collections.Counter((v, "layers" if "layers" in l else "effects" if "effects" in l else "still", len(l.get("layers", l.get("effects", [])))) for _, v, l in looks))
kinds = collections.Counter()
def walk(x):
    if isinstance(x, list) and x and isinstance(x[0], str): kinds[x[0]] += 1
    elif isinstance(x, list): [walk(y) for y in x]
    elif isinstance(x, dict): [walk(y) for y in x.values()]
walk(art["cards"])
print("MOVING", kinds)
for c in ("BE_012", "EX1_298"):
    print("LOOK", c, json.dumps(art["cards"][c]))


def shot(name, image, width=1280):
    image = image.convert("RGB"); image.thumbnail((width, 3000)); data = io.BytesIO(); image.save(data, "JPEG", quality=80)
    text = base64.b64encode(data.getvalue()).decode()
    print("SHOT-BEGIN", name)
    for i in range(0, len(text), 2000): print(text[i:i + 2000])
    print("SHOT-END", flush=True)


def dxt(data, w, h, alpha):
    size = 16 if alpha else 8
    b = np.frombuffer(data, np.uint8).reshape(-(-h // 4), -(-w // 4), size)
    c = b[..., size - 8:]
    c0, c1 = c[..., 0].astype(int) | c[..., 1].astype(int) << 8, c[..., 2].astype(int) | c[..., 3].astype(int) << 8
    def rgb(x): return np.stack([(x >> 11) * 255 // 31, (x >> 5 & 63) * 255 // 63, (x & 31) * 255 // 31], -1)
    p0, p1 = rgb(c0), rgb(c1)
    four = (c0 > c1) | alpha
    p2 = np.where(four[..., None], (2 * p0 + p1) // 3, (p0 + p1) // 2)
    p3 = np.where(four[..., None], (p0 + 2 * p1) // 3, 0)
    pal = np.stack([p0, p1, p2, p3], -2)
    bits = sum(c[..., 4 + i].astype(np.uint32) << 8 * i for i in range(4))
    out = np.zeros((b.shape[0] * 4, b.shape[1] * 4, 4))
    for y in range(4):
        for x in range(4):
            i = (bits >> 2 * (4 * y + x) & 3).astype(int)
            out[y::4, x::4, :3] = np.take_along_axis(pal, i[..., None, None].repeat(3, -1), -2)[..., 0, :]
            out[y::4, x::4, 3] = np.where(~four & (i == 3), 0, 255)
    if alpha:
        a0, a1 = b[..., 0].astype(int), b[..., 1].astype(int)
        ab = sum(b[..., 2 + i].astype(np.uint64) << np.uint64(8 * i) for i in range(6))
        ap = [a0, a1] + [np.where(a0 > a1, ((7 - i) * a0 + i * a1) // 7, ((5 - i) * a0 + i * a1) // 5 if i < 5 else (0 if i == 5 else 255)) for i in range(1, 7)]
        ap = np.stack(ap, -1)
        for y in range(4):
            for x in range(4):
                i = (ab >> np.uint64(3 * (4 * y + x)) & np.uint64(7)).astype(int)
                out[y::4, x::4, 3] = np.take_along_axis(ap, i[..., None], -1)[..., 0]
    return out[:h, :w] / 255


cache = {}
def texture(n):
    if n not in cache:
        file, w, h, kind, wu, wv, *place = T[n]
        key, base = art["files"][file]
        first, size = span(place)
        data = take(fetch(*(s + f"{key[:2]}/{key[2:4]}/{key}" for s in art["servers"]), start=base + first, size=size), place)
        if kind == 10: image = dxt(data, w, h, False)
        elif kind == 12: image = dxt(data, w, h, True)
        else:
            a = np.frombuffer(data, np.uint8).reshape(h, w, -1) / 255
            one, zero = np.ones((h, w, 1)), np.zeros((h, w, 3))
            image = {1: lambda: np.concatenate([one, one, one, a], -1), 3: lambda: np.concatenate([a, one], -1), 4: lambda: a, 5: lambda: a[..., [1, 2, 3, 0]], 63: lambda: np.concatenate([a, zero[..., :2], one], -1)}[kind]()
        cache[n] = image, wu, wv
    return cache[n]


def sample(n, uv):
    tex, wu, wv = texture(n)
    h, w = tex.shape[:2]
    x, y = uv[..., 0] * w - .5, uv[..., 1] * h - .5
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    X = (lambda i: np.clip(i, 0, w - 1)) if wu == 1 else (lambda i: i % w)
    Y = (lambda i: np.clip(i, 0, h - 1)) if wv == 1 else (lambda i: i % h)
    return (tex[Y(y0), X(x0)] * (1 - fx) + tex[Y(y0), X(x0 + 1)] * fx) * (1 - fy) + (tex[Y(y0 + 1), X(x0)] * (1 - fx) + tex[Y(y0 + 1), X(x0 + 1)] * fx) * fy


def rot(p, a):
    c, s = math.cos(a), math.sin(a)
    return np.stack([p[..., 0] * c + p[..., 1] * s, -p[..., 0] * s + p[..., 1] * c], -1)


def at(x, t):
    if not isinstance(x, list): return x
    kind, *v = x
    if kind == "r": return v[0] + v[1] * t
    if kind == "n":
        speed, low, high, seed = v
        s = t * speed; i = math.floor(s); f = s - i; f = f * f * (3 - 2 * f)
        r = lambda n: (math.sin(n * 127.1 + seed * 311.7) * 43758.5453) % 1
        return low + (high - low) * (r(i) * (1 - f) + r(i + 1) * f)
    keys = [v[i:i + 4] for i in range(0, len(v), 4)]
    a, b = keys[0][0], keys[-1][0]
    t = a + (t - a) % (b - a)
    for k, n in zip(keys, keys[1:]):
        if t <= n[0]:
            d = n[0] - k[0]
            if k[3] >= 1e9 or n[2] >= 1e9 or d <= 0: return k[1]
            s = (t - k[0]) / d
            return (2 * s**3 - 3 * s**2 + 1) * k[1] + (s**3 - 2 * s**2 + s) * k[3] * d + (3 * s**2 - 2 * s**3) * n[1] + (s**3 - s**2) * n[2] * d
    return keys[-1][1]


def draw(l, uv, t):
    if "area" in l:
        uv = uv * np.array(l["area"][:2]) + np.array(l["area"][2:])
    mask = sample(l["mask"], uv) if "mask" in l else np.ones(uv.shape[:2] + (4,))
    get = lambda x, k, d: np.array([at(e, t) for e in x.get(k, d)], float)
    if "layers" in l:
        places, last = [], uv
        for i, x in enumerate(l["layers"]):
            T_, R, S = get(x, "move", [0, 0, 0, 0]), get(x, "turn", [0, 0, .5, .5]), get(x, "size", [1, 1, .5, .5])
            p = uv + (last - uv) * x.get("inherit", 0)
            c = R[2:] - T_[:2]; p = c + rot(p - c, R[0] + R[1])
            c = S[2:] - T_[:2]; p = c + (p - c) * S[:2]
            last = p + T_[:2] + T_[2:]; places.append(last)
        push, main, texels = 0, 0, {}
        for i in range(len(places) - 1, -1, -1):
            x = l["layers"][i]
            if "texture" not in x: continue
            p, blue = places[i] + push * .001 if i < len(places) - 1 else places[i], 1
            if "flow" in x:
                f = sample(x["flow"], p); p, blue = f[..., :2], f[..., 2]
                T_, R, S = get(x, "flowMove", [0, 0, 0, 0]), get(x, "flowTurn", [0, 0, .5, .5]), get(x, "flowSize", [1, 1, .5, .5])
                c = R[2:] - T_[:2]; p = c + rot(p - c, R[0] + R[1])
                c = S[2:] - T_[:2]; p = c + (p - c) * S[:2] + T_[:2] + T_[2:]
            c = sample(x["texture"], p).copy(); c[..., 3] *= blue
            m = np.minimum(mask @ get(x, "mask", 0), 1) * c[..., 3]
            D = get(x, "push", [0, 0, 0, 0])
            main = main + c[..., :2] * D[:2] * (m * (m if i else 1))[..., None]
            push = push + c[..., :2] * D[2:] * (m * (m if i > 1 else 1))[..., None]
            texels[i] = c, m
        base = sample(l["main"], uv + main * .001)
        for i, x in enumerate(l["layers"]):
            if i not in texels: continue
            c, m = texels[i]; C = get(x, "color", [1, 1, 1, 1]); B = get(x, "blend", [0, 0, 0, 0]); P = c * (C * C[3]); r = base
            if B[3] > 0: r = base + (P - base) * np.clip(P[..., 3:] * B[3], 0, 1)
            r = r + P * r * B[1]; r = r + P * B[0]
            if B[2] > 0:
                o = np.where(r < .5, 2 * r * P, 1 - 2 * (1 - r) * (1 - P)); r = base + (o - base) * B[2]
            base = base + (r - base) * m[..., None]
        return np.clip(base, 0, 1)
    if "effects" not in l:
        return sample(l["main"], uv)
    light, push, glow = [0, 0, 0], 0, 0
    cover = {}
    for i, x in enumerate(l["effects"]):
        if not x: continue
        sway = x.get("sway", [0, 0, 0, 0, 0]); o = math.sin(t * sway[0]) * np.array(sway[1:3]) + np.array(sway[3:])
        size, blue = np.array(x["size"]), 1
        if "flow" in x:
            a, ox, oy, sx, sy = x["flowAt"]
            f = sample(x["flow"], (rot(uv - .5, a) + .5 + np.array([ox, oy])) * np.array([sx, sy]))
            p, blue = f[..., :2] * size + np.array(x["scroll"][1:]) * t + o, f[..., 2:3]
        elif "turn" in x:
            v, cx, cy = x["turn"]; p = rot((uv - np.array([cx, cy])) * size, v * t + o[0]) + .5
        else:
            a, sx, sy = x["scroll"]; p = (rot(uv - .5, a) + .5 + np.array([sx, sy]) * t + o) * size
        c = np.abs(x.get("invert", 0) - sample(x["texture"], p)) if i < 3 else sample(x["texture"], p)
        if "push" in x: push = push + (c[..., 0] - .5) * mask[..., i] * x["push"]
        k = 1
        if "pulse" in x:
            amount, rate, gain, clip = x["pulse"]; k = 1 + amount * (min(max((math.sin(t * rate) + clip) * gain, 0), 1) - 1)
        c = c * blue
        if i == 3 or (i == 2 and "covers" in l): cover[i] = c * np.array(x["color"][:3] + [1]), mask[..., i:i + 1] * k * x["color"][3]
        else: light[i] = c[..., :3] * np.array(x["color"][:3]) * mask[..., i:i + 1] * k
    mix = l.get("mix", [0, 0])
    fx = (light[0] + light[1]) * .5; fx = fx + (light[0] * light[1] - fx) * mix[0]
    if "covers" not in l:
        old = fx; fx = (fx + light[2]) * .5; fx = fx + (old * light[2] - fx) * mix[1]
    warp = np.array(l.get("warp", [1, 1]))
    out = sample(l["main"], uv + warp * push[..., None] if not isinstance(push, int) else uv)[..., :3]
    where = np.clip(mask[..., 0] + mask[..., 1] + (0 if "covers" in l else mask[..., 2]), 0, 1)[..., None]
    out = out + where * (fx + l.get("glow", 0))
    for i in sorted(cover):
        c, k = cover[i]
        if i == 3:
            out = np.clip(out, 0, 1)
        if i == 3 and "adds" in l: out = out + c[..., :3] * k
        else: out = np.clip(out + (c[..., :3] - out) * c[..., 3:] * k, 0, 1) if i == 3 else out + (c[..., :3] - out) * c[..., 3:] * k
    return np.clip(out, 0, 1)


size = 200
y, x = np.mgrid[0:size, 0:size]
uv = np.stack([(x + .5) / size, 1 - (y + .5) / size], -1)
import random
random.seed(5)
picks = [("BE_012", "golden"), ("EX1_298", "golden"), ("CS2_029", "golden"), ("BE_012", "signature")] + [(c, v) for c, v, l in random.sample([x for x in looks if x[1] == "golden"], 36)] + [(c, v) for c, v, l in random.sample([x for x in looks if x[1] == "signature"], 8)]
rows, names = [], []
for c, v in picks:
    l = art["cards"][c][v]
    try:
        frames = [sample(l["main"], uv)[..., :3]] + [draw(l, uv, t)[..., :3] for t in (1.0, 4.0)]
    except Exception as e:
        print("FAILED", c, v, repr(e), json.dumps(l)[:500]); continue
    rows.append(np.concatenate(frames, 1)); names.append(f"{c} {v}")
print("PICKS", names)
for i in range(0, len(rows), 16):
    part = rows[i:i + 16]
    part += [np.zeros_like(part[0])] * (-len(part) % 2)
    grid = np.concatenate([np.concatenate(part[j:j + 2], 1) for j in range(0, len(part), 2)], 0)
    shot(f"sheet{i // 16}", Image.fromarray((np.clip(grid, 0, 1) * 255).astype(np.uint8)), 1200)
print("DONE")
