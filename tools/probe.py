"""Scratch: draw a few golden and signature cards the way the game does, to see whether it can be done."""
import base64, collections, concurrent.futures, io, json, math, re, sys, time
import numpy as np
from PIL import Image
from card_links import number, read_manifest, read_tables
from game_files import Game, check, unpack
from game_sounds import Reader
from sound_places import find, pieces_start, read_bundle, span
from unity_file import UnityFile

CARDS = ["BE_012", "EX1_298", "EX1_016", "CS2_033"]
UBER, OLD = 7247280551388784969, 414888057257242881
WRAP, KEEP = {}, []


def shot(name, image, width=360):
    image = image.convert("RGB")
    image.thumbnail((width, 2000))
    data = io.BytesIO()
    image.save(data, "JPEG", quality=82)
    text = base64.b64encode(data.getvalue()).decode()
    print("SHOT-BEGIN", name)
    for i in range(0, len(text), 2000):
        print(text[i:i + 2000])
    print("SHOT-END", flush=True)


def rot(p, a):
    c, s = math.cos(a), math.sin(a)
    return np.stack([p[..., 0] * c + p[..., 1] * s, -p[..., 0] * s + p[..., 1] * c], -1)


def sample(tex, uv):
    """Bilinear with repeat. Row 0 of the array is v = 0."""
    h, w = tex.shape[:2]
    x, y = uv[..., 0] * w - 0.5, uv[..., 1] * h - 0.5
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    wu, wv = WRAP.get(id(tex), (0, 0))
    X = (lambda i: np.clip(i, 0, w - 1)) if wu == 1 else (lambda i: i % w)
    Y = (lambda i: np.clip(i, 0, h - 1)) if wv == 1 else (lambda i: i % h)
    a, b = tex[Y(y0), X(x0)], tex[Y(y0), X(x0 + 1)]
    c, d = tex[Y(y0 + 1), X(x0)], tex[Y(y0 + 1), X(x0 + 1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def curve(c, t):
    keys = c["m_Curve"]
    if not keys:
        return 0.0
    a, b = keys[0]["time"], keys[-1]["time"]
    if b > a and (t < a or t > b):
        wrap = c["m_PreInfinity"] if t < a else c["m_PostInfinity"]
        t = a + (t - a) % (b - a) if wrap == 1 else min(max(t, a), b)
    for k, n in zip(keys, keys[1:]):
        if t <= n["time"]:
            d = n["time"] - k["time"]
            if d <= 0:
                return n["value"]
            s = (t - k["time"]) / d
            m0, m1 = k["outSlope"] * d, n["inSlope"] * d
            if not (math.isfinite(m0) and math.isfinite(m1)):
                return k["value"]
            return (2 * s**3 - 3 * s**2 + 1) * k["value"] + (s**3 - 2 * s**2 + s) * m0 + (-2 * s**3 + 3 * s**2) * n["value"] + (s**3 - s**2) * m1
    return keys[-1]["value"]


def noise(t, seed):
    i = math.floor(t)
    f = t - i
    r = lambda n: (math.sin(n * 127.1 + seed * 311.7) * 43758.5453) % 1
    f = f * f * (3 - 2 * f)
    return r(i) * (1 - f) + r(i + 1) * f


def values(look, move, t):
    """The material's vectors at a time."""
    out = {k: [c["r"], c["g"], c["b"], c["a"]] for k, c in look["m_SavedProperties"]["m_Colors"]}
    for a in (move or {"animations": []})["animations"]:
        name = a["materialPropertyName"]
        v = list(out.get(name, [0, 0, 0, 0]))
        for e in a["animationElement"]:
            i, set_to, any_on = e["element"], 0.0, False
            if e["animationCurve"]["enabled"]:
                c = e["animationCurve"]
                set_to, any_on = set_to + curve(c["animationCurve"], t * c["speed"]) * c["scale"] + c["offset"], True
            if e["randomAnimation"]["enabled"]:
                r = e["randomAnimation"]
                n = r["minValue"] + (r["maxValue"] - r["minValue"]) * noise(t * r["speed"], r["seed"] + i)
                k = curve(r["intensityCurve"], t * r["intensitySpeed"]) if r["intensityCurve"]["m_Curve"] else 1
                set_to, any_on = set_to + n * r["scale"] * k, True
            if e["incrementingValue"]:
                set_to, any_on = set_to + e["incrementingSpeed"] * t, True
            if any_on:
                v[i] = set_to
        out[name] = v
    return out


def draw_uber(look, move, tex, uv, t):
    v = values(look, move, t)
    keys = set(look.get("m_ValidKeywords") or [])
    top = 5 if "_LAYER5" in keys else 4 if "_LAYER4" in keys else 3
    mask = sample(tex["_MaskTex"], uv) if "_MaskTex" in tex else np.ones(uv.shape[:2] + (4,))
    inherit = v.get("_Layers_Inherit_Transform", [0, 0, 0, 0])
    places, last = {}, uv
    for i in range(1, top + 1):
        T, R, S = (np.array(v.get(f"_Layer{i}_{k}", d)) for k, d in (("Translate", [0, 0, 0, 0]), ("Rotate", [0, 0, .5, .5]), ("Scale", [1, 1, .5, .5])))
        p = uv if i == 1 else uv + (last - uv) * inherit[i - 2]
        c = R[2:] - T[:2]
        p = c + rot(p - c, R[0] + R[1])
        c = S[2:] - T[:2]
        p = c + (p - c) * S[:2]
        last = places[i] = p + T[:2] + T[2:]
    push = np.zeros_like(uv)   # what the layers above do to the ones below
    main = np.zeros_like(uv)
    texels = {}
    for i in range(top, 0, -1):
        L = f"_Layer{i}_"
        p = places[i] + push * 0.001
        blue = 1.0
        if f"_LAYER{i}_FLOWMAP" in keys or f"_LAYER{i}_FLOWMAP_ROTATION" in keys:
            f = sample(tex[L + "FlowTex"], p) if L + "FlowTex" in tex else np.zeros(uv.shape[:2] + (4,))
            T, R, S = (np.array(v.get(L + k, d)) for k, d in (("FlowTranslate", [0, 0, 0, 0]), ("FlowRotate", [0, 0, .5, .5]), ("FlowScale", [1, 1, .5, .5])))
            p, blue = f[..., :2], f[..., 2]
            if f"_LAYER{i}_FLOWMAP_ROTATION" in keys:
                c = R[2:] - T[:2]
                p = c + rot(p - c, R[0] + R[1])
            c = S[2:] - T[:2]
            p = c + (p - c) * S[:2] + T[:2] + T[2:]
        x = sample(tex[L + "Tex"], p).copy() if L + "Tex" in tex else np.zeros(uv.shape[:2] + (4,))
        x[..., 3] *= blue
        m = np.minimum(mask @ np.array(v.get(L + "Mask", [0, 0, 1, 0])), 1) * x[..., 3]
        D = np.array(v.get(L + "Distortion", [0, 0, 0, 0]))
        main += x[..., :2] * D[:2] * (m * (m if i > 1 else 1))[..., None]
        if i > 1:
            push = push + x[..., :2] * D[2:] * (m * (m if i > 2 else 1))[..., None]
        texels[i] = x, m
    base = sample(tex["_MainTex"], uv + main * 0.001)
    for i in range(1, top + 1):
        x, m = texels[i]
        L = f"_Layer{i}_"
        C, B = np.array(v.get(L + "Color", [1, 1, 1, 1])), v.get(L + "Blend", [0, 0, 0, 0])
        P = x * (C * C[3])
        r = base
        if B[3] > 0:
            r = base + (P - base) * np.clip(P[..., 3:] * B[3], 0, 1)
        r = r + P * r * B[1]
        r = r + P * B[0]
        if B[2] > 0:
            o = np.where(r < 0.5, 2 * r * P, 1 - 2 * (1 - r) * (1 - P))
            r = base + (o - base) * B[2]
        base = base + (r - base) * m[..., None]
    return np.clip(base, 0, 1)


def draw_old(look, move, tex, uv, t):
    s = look["m_SavedProperties"]
    f = collections.defaultdict(float, dict(s["m_Floats"]))
    c = {k: np.array([x["r"], x["g"], x["b"], x["a"]]) for k, x in s["m_Colors"]}
    keys = set(look.get("m_ValidKeywords") or [])
    t = (t / 20 + f["_Seed"]) * f.get("_TimeScale", 1)
    black = np.zeros((2, 2, 4))
    get = lambda n: tex.get(n, black)
    def osc(i):
        o = c.get(f"_Fx{i}_Oscillation", np.array([1, 1, 0, 0]))
        return math.sin(t * f[f"_Fx{i}_OscillationSpeed"]) * o[:2] + o[2:]
    def pulse(i, sign=1):
        x = min(max((math.sin(t * f[f"_Fx{i}_PusleRate"]) + sign * f[f"_Fx{i}_PusleClip"]) * f[f"_Fx{i}_PusleIntensity"], 0), 1)
        return 1 + f[f"_Fx{i}_PusleAmount"] * (x - 1)
    two = lambda n: np.array([f[n + "X"], f[n + "Y"]])
    def scroll(i):
        return (rot(uv - .5, f[f"_Fx{i}_ScrollAngle"]) + .5 + two(f"_Fx{i}_Scroll") * t + osc(i)) * two(f"_Fx{i}_Scale")
    def turn(i):
        return rot((uv - (two(f"_Fx{i}_Rotation") + .5)) * two(f"_Fx{i}_Scale"), f[f"_Fx{i}_RotSpeed"] * t + osc(i)[0]) + .5
    mask = sample(get("_MaskTex"), uv)
    how, blue = f["_Fx1_ScrollRotateFlow"], 1.0
    if how > 1:
        p = (rot(uv - .5, f["_Fx1_FlowAngle"]) + .5 + two("_Fx1_FlowOffset")) * two("_Fx1_FlowScale")
        flow = sample(tex.get("_Fx1_FlowMap", np.ones((2, 2, 4))), p)
        p, blue = flow[..., :2] * two("_Fx1_Scale") + two("_Fx1_FlowScroll") * t + osc(1), flow[..., 2:3]
    else:
        p = turn(1) if how > 0 else scroll(1)
    x1 = np.abs(f["_Fx1_Invert"] - sample(get("_Fx1_Tex"), p))
    c1 = blue * x1[..., :3] * c["_Fx1_Color"][:3] * c["_Fx1_Color"][3] * f["_Fx1_Intensity"] * mask[..., :1] * pulse(1)
    d = (x1[..., 0] - .5) * mask[..., 0] * f["_Fx1_Distortion"]
    spin = f["_Fx2_ScrollRotate"] > 0
    x2 = np.abs(f["_Fx2_Invert"] - sample(get("_Fx2_Tex"), turn(2) if spin else scroll(2)))
    c2 = x2[..., :3] * c["_Fx2_Color"][:3] * c["_Fx2_Color"][3] * f["_Fx2_Intensity"] * mask[..., 1:2] * pulse(2, -1 if spin else 1)
    d = d + (x2[..., 0] - .5) * mask[..., 1] * f["_Fx2_Distortion"]
    fx = (c1 + c2) * .5
    fx = fx + (c1 * c2 - fx) * f["_Fx2_Blend"]
    spin = f["_Fx3_ScrollRotate"] > 0
    p, blue = turn(3) if spin else scroll(3), 1.0
    if "FX3_FLOWMAP" in keys:
        flow = sample(tex.get("_Fx3_FlowMap", np.ones((2, 2, 4))), (uv + two("_Fx3_FlowOffset")) * two("_Fx3_FlowScale"))
        p, blue = flow[..., :2] * two("_Fx3_Scale") + two("_Fx3_FlowScroll") * t + osc(3), flow[..., 2:3]
    x3 = np.abs(f["_Fx3_Invert"] - sample(get("_Fx3_Tex"), p))
    d = d + (x3[..., 0] - .5) * mask[..., 2] * f["_Fx3_Distortion"]
    x3 = blue * x3
    add = "FX3_ALPHABLEND" not in keys
    if add:
        c3 = x3[..., :3] * c["_Fx3_Color"][:3] * c["_Fx3_Color"][3] * f["_Fx3_Intensity"] * mask[..., 2:3] * pulse(3, -1 if spin else 1)
        fx, old = (fx + c3) * .5, fx
        fx = fx + (old * c3 - fx) * f["_Fx3_Blend"]
    main = sample(tex["_MainTex"], uv + c["_DistortionVector"][:2] * d[..., None])[..., :3]
    where = np.clip(mask[..., 0] + mask[..., 1] + (mask[..., 2] if add else 0), 0, 1)[..., None]
    out = main + where * (fx + f["_FxBrightness"] * f["_FxIntensity"])
    if not add:
        P = x3 * c["_Fx3_Color"]
        out = out + (P[..., :3] * f["_Fx3_ColorIntensity"] - out) * (mask[..., 2] * P[..., 3])[..., None] * pulse(3, -1 if spin else 1) * f["_Fx3_Intensity"]
    if "LAYER4" in keys:
        x4 = sample(get("_Fx4_Tex"), scroll(4)) * c["_Fx4_Color"]
        out = np.clip(out, 0, 1) if True else out
        over = np.clip(out + (x4[..., :3] * f["_Fx4_ColorIntensity"] - out) * x4[..., 3:], 0, 1)
        plus = x4[..., :3] * f["_Fx4_ColorIntensity"] + out
        both = plus + (over - plus) * f["_Fx4_AddAlpha"]
        out = out + (both - out) * mask[..., 3:] * pulse(4) * f["_Fx4_Intensity"]
    return np.clip(out, 0, 1)


def trees(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        if things.inside.get(n):
            thing = things._things[things.inside[n]]
            out[n] = thing.read_typetree() | {"_files": [e.path.split("/")[-1] for e in thing.assets_file.externals], "_own": thing.assets_file.name}
    return out


def definitions(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if "m_PlayEffectDef" in tree:
                out[n] = {k: number(v) for k, v in tree.items() if isinstance(v, str) and number(v)}
    return out


def main():
    start = time.time()
    game = Game()
    reader = Reader(game)
    cards, where = read_manifest(reader.one("asset_manifest.unity3d"))
    defs = {}
    for _, part in reader.many("Definitions", {cards[c] for c in CARDS}, where, definitions):
        defs |= part
    wanted = {v for d in defs.values() for k, v in d.items() if k in ("m_GoldenPortraitMaterialPath", "m_SignaturePortraitMaterialPath", "m_GoldenUberShaderAnimationPath", "m_SignatureUberShaderAnimationPath")}
    assets = {}
    for _, part in reader.many("Looks", wanted, where, trees):
        assets |= part

    # Which file has which inner name? Read the start of every file with textures.
    kinds = collections.defaultdict(lambda: [0, 0])
    texture_files = [f for f in game.files if "-texture-" in f[0]]
    for f in texture_files:
        k = re.sub(r"-[0-9a-f]{8}-", "-X-", f[0].split("/")[-1]).rsplit("-", 1)[0]
        kinds[k][0] += 1; kinds[k][1] += f[2]
    print("TEXTURE FILES", len(texture_files), sum(f[2] for f in texture_files) / 1e6, "MB", {k: (n, round(s / 1e6)) for k, (n, s) in sorted(kinds.items(), key=lambda x: -x[1][1])[:12]})
    def names_of(f):
        key, begin, size = game.where(f)
        head = game._item("data", key, "", begin, min(size or 1 << 20, 400_000))
        first = pieces_start_quick(head)
        plain = b"".join(head[first + 65537 * i + 1: first + 65537 * (i + 1)] for i in range(6))
        try:
            blocks, files = read_bundle(plain)
            return f, blocks, files, first
        except Exception as e:
            return f, None, repr(e), first
    def pieces_start_quick(head):
        return int.from_bytes(head[4:8], "big") or 8
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(16) as pool:
        tables = list(pool.map(names_of, texture_files))
    bad = [x for x in tables if x[1] is None]
    print("TABLES", len(tables), "bad", len(bad), bad[:2], round(time.time() - t0, 1), "s")
    owner = {name: f for f, blocks, files, _ in tables if blocks for name in files}
    by_file = {f[0]: (blocks, files, first) for f, blocks, files, first in tables if blocks}
    opened = {}
    def texture(cab, path):
        f = owner.get(cab)
        if not f:
            return None
        if f[0] not in opened:
            opened[f[0]] = UnityFile(game.read(f), reader._unity)
        thing = opened[f[0]]._things[path]
        tree = thing.read_typetree()
        blocks, files, first = by_file[f[0]]
        s = tree["m_StreamData"]
        place = find(blocks, files[s["path"].split("/")[-1]] + s["offset"], s["size"]) if s["path"] else None
        image = np.asarray(thing.read().image.convert("RGBA"), np.float64)[::-1] / 255
        t = tree["m_TextureSettings"]
        WRAP[id(image)] = (t["m_WrapU"], t["m_WrapV"])
        KEEP.append(image)
        used.append((t["m_WrapU"], t["m_WrapV"], t["m_FilterMode"], tree["m_Name"], tree["m_TextureFormat"], tree["m_Width"], tree["m_Height"], place and place[1]))
        return image
    size = 384
    movies = {}
    y, x = np.mgrid[0:size, 0:size]
    uv = np.stack([(x + .5) / size, 1 - (y + .5) / size], -1)
    for card in CARDS:
        d = defs[cards[card]]
        for kind in ("Golden", "Signature"):
            look = assets.get(d.get(f"m_{kind}PortraitMaterialPath"))
            if not look:
                continue
            move = assets.get(d.get(f"m_{kind}UberShaderAnimationPath"))
            used = []
            tex = {}
            for k, v in look["m_SavedProperties"]["m_TexEnvs"]:
                p = v["m_Texture"]
                if p["m_PathID"] and k != "_ShadowTex":
                    cab = look["_files"][p["m_FileID"] - 1] if p["m_FileID"] else look["_own"]
                    image = texture(cab, p["m_PathID"])
                    if image is None:
                        print("MISSING", card, kind, k, cab)
                    else:
                        tex[k] = image
            if "_MainTex" not in tex:
                n = d.get(f"m_{kind}PortraitTexturePath") or d["m_PortraitTexturePath"]
                bundle = next(f for f in game.files if f[0].endswith("/" + where[n]))
                opened.setdefault(bundle[0], UnityFile(game.read(bundle), reader._unity))
                thing = opened[bundle[0]]
                tex["_MainTex"] = np.asarray(thing._things[thing.inside[n]].read().image.convert("RGBA"), np.float64)[::-1] / 255
            print("CARD", card, kind, "uber" if look["m_Shader"]["m_PathID"] == UBER else "old", look.get("m_ValidKeywords"), used)
            draw = draw_uber if look["m_Shader"]["m_PathID"] == UBER else draw_old
            movies[card, kind] = [draw(look, move, tex, uv, i / 15)[..., :3] for i in range(75)]
    import os, subprocess
    os.makedirs("f", exist_ok=True)
    crops = {("BE_012", "Golden"): (0.115, 0.0, 0.86, 1.0), ("EX1_298", "Golden"): (0.09, 0.02, 0.88, 0.98), ("EX1_016", "Golden"): (0.02, 0.02, 0.94, 0.98), ("BE_012", "Signature"): (0.2, 0.08, 0.79, 0.93), ("CS2_033", "Golden"): (0.06, 0.1, 1.0, 0.92)}
    picks = [("BE_012", "Golden"), ("BE_012", "Signature"), ("EX1_298", "Golden"), ("EX1_016", "Golden")]
    for i in range(75):
        sheet = Image.new("RGB", (4 * 300, 360), (60, 18, 16))
        for n, key in enumerate(picks):
            im = Image.fromarray((np.clip(movies[key][i], 0, 1) * 255).astype(np.uint8))
            l, t, r_, b = crops[key]
            im = im.crop((int(l * size), int(t * size), int(r_ * size), int(b * size)))
            k = max(290 / im.width, 350 / im.height)
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
            x0, y0 = (im.width - 290) // 2, (im.height - 350) // 3
            sheet.paste(im.crop((x0, y0, x0 + 290, y0 + 350)), (n * 300 + 5, 5))
        sheet.save(f"f/{i:03}.png")
        if i in (0, 20, 45, 70):
            shot(f"frame{i:02}", sheet, 1200)
    subprocess.run("ffmpeg -loglevel error -y -framerate 15 -i f/%03d.png -c:v libx264 -crf 20 -pix_fmt yuv420p -movflags +faststart golden.mp4", shell=True, check=True)
    data = base64.b64encode(open("golden.mp4", "rb").read()).decode()
    print("FILE-BEGIN golden.mp4", len(data))
    for i in range(0, len(data), 4000):
        print(data[i:i + 4000])
    print("FILE-END")
    print("DONE", round(time.time() - start), "s")


main()
