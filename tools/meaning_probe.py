"""Scratch: tests what some settings mean: which reading lets the most things vanish at the end that slide a texture away?"""
import collections, multiprocessing, time, traceback
import numpy as np
from entrances import Entrances, summons_in, AFTER
from entrance_show import Show, LONGEST
from card_links import read_tables
from dia import Dia
from model_motion import crc
P = U = D = None
G = np.array([(u, v) for u in np.linspace(.02, .98, 9) for v in np.linspace(.02, .98, 9)])
def sample(im, uv, clamp):
    h, w = im.shape[:2]; uv = np.clip(uv, 0, 1) if clamp else uv % 1
    x = np.clip((uv[:, 0] * w).astype(int), 0, w - 1); y = np.clip(((1 - uv[:, 1]) * h).astype(int), 0, h - 1); return im[y, x]
def ways(st):
    s, o = np.array(st[:2]), np.array(st[2:]); u, v = G[:, 0], G[:, 1]; T = lambda q: q * s + o; pair = lambda a, b: np.stack([a, b], 1)
    first = {"swap": pair(v, u), "turn": pair(1 - v, u), "back": pair(v, 1 - u)}; after = T(G); out = {f"{k} then place": T(q) for k, q in first.items()}
    return out | {"place then swap": pair(after[:, 1], after[:, 0]), "place then turn": pair(1 - after[:, 1], after[:, 0]), "place then back": pair(after[:, 1], 1 - after[:, 0])}
def work(job):
    n, card = job; mask, slides, plain = collections.Counter(), [], []
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return card, mask, slides, plain
        makes = Entrances(P, U); s = Show(P, thing); length = min(LONGEST, s.lands + AFTER); pictures = {}
        for i, node in enumerate(s.nodes):
            if not node.materials or not (node.mesh or node.system) or not (node.drawn or i in s.visible): continue
            for piece, key in enumerate(node.materials):
                if not key: continue
                try: m = makes.materials[key]
                except ValueError: continue
                if not m["shader"].startswith("FX/CommonFX"): continue
                f = lambda k: m["floats"].get(k, m["defaults"].get(k, 0)); words = m["keywords"]; second = "_SECONDTEXTURE_MASK" in words
                if second:
                    c = m["colors"].get("_Color2", [1, 1, 1, 1])[:3]; k = f("_ColorMul2"); what = "zero" if max(c) * k == 0 else "one" if min(c) > .97 and abs(k - 1) < .03 else "white x" + ("<1" if k < 1 else "<5" if k < 5 else ">5") if min(c) > .9 else "colored"
                    mask[what, "ramp" if "_COLORING_RAMP" in words else "plain", "second alpha dissolves" if "_DISSOLVE_SECONDALPHA" in words else ""] += 1
                if node.system or not s.changes(i): continue
                now = s.material(i, piece, m, length - .05); start = s.material(i, piece, m, s.lands)
                for slot, swap, clamp, kind in (("_MainTex", "_SwapUV", "_ClampUV", "_TEXTURETYPE_"), ("_SecondTex", "_SecondTexSwapUV", "_SecondTexClampUV", "_SECONDTEXTURETYPE_")):
                    if slot + "_ST" not in now or not f(clamp) or slot not in m["textures"] or (slot == "_SecondTex" and not second): continue
                    which, size, offset = m["textures"][slot]; st = [*size, *offset]; st = [now[slot + "_ST"].get(j, x) for j, x in enumerate(st)]
                    if -1 < st[2] < 1 and -1 < st[3] < 1 and 0 <= st[2] + .5 * st[0] <= 1 and 0 <= st[3] + .5 * st[1] <= 1: continue
                    if which not in pictures: pictures[which] = D.tex(which)["image"].astype(float) / 255
                    im = pictures[which]; word = next((w for w in words if w.startswith(kind)), kind + "RGBA"); k = 0 if word.endswith("RGBR") else None; one = lambda q: (sample(im, q, True)[:, 0] if word.endswith("RGBR") else sample(im, q, True)[:, 3] if word.endswith(("RGBA", "AAAA")) else sample(im, q, True)[:, :3].mean(1)).max()
                    if f(swap): slides.append((P.tree(which)["m_Name"], [round(x, 2) for x in st], {k: round(float(one(q)), 2) for k, q in ways(st).items()}))
                    else: plain.append((P.tree(which)["m_Name"], [round(x, 2) for x in st], round(float(one(np.array(st[:2]) * G + np.array(st[2:]))), 2)))
    except Exception: slides.append(("BAD", traceback.format_exc()[-300:], {}))
    P.forget(12); D._tex.clear(); pictures.clear() if 'pictures' in dir() else None
    return card, mask, slides, plain
def main():
    global P, U, D
    t0 = time.time(); D = Dia(); P = D.parts; U = D.reader.unity; collectible = read_tables(D.reader.one("dbf.unity3d")).collectible; by = {n: c for c, n in P.cards.items() if c in collectible}; wanted = {}
    for _, found in D.reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    jobs = sorted(((x, sorted(c)[0]) for x, c in wanted.items()), key=lambda j: P.where.get(j[0]) or "")[::2]; masks = collections.Counter(); cards = collections.defaultdict(set); slides, plain = [], []
    with multiprocessing.get_context("fork").Pool(3) as pool:
        for card, mask, a, b in pool.imap(work, jobs, chunksize=4):
            masks += mask; [cards[k].add(card) for k in mask]; slides += [(card, *x) for x in a]; plain += [(card, *x) for x in b]
    for k, v in masks.most_common(): print("MASK", v, len(cards[k]), "cards", k, sorted(cards[k])[:8])
    good = [x for x in slides if x[3]]; print("SLIDES", len(good), {k: round(sum(x[3][k] < .06 for x in good) / max(len(good), 1), 3) for k in (good[0][3] if good else ())})
    for x in good[:40]: print("  SLIDE", *x)
    print("PLAIN", len(plain), "hidden", sum(x[3] < .06 for x in plain), "nearly", sum(.06 <= x[3] < .2 for x in plain))
    for x in [x for x in plain if x[3] >= .06][:25]: print("  SEEN", *x)
    names = {crc(n) & 0x0FFFFFFF: n for n in WORDS.split()}; print("LOST", [(h, names.get(h)) for h in (115317548,)])
    for x in slides:
        if not x[3]: print(*x[:3]); break
    print("ALL", round(time.time() - t0), "s")
WORDS = "_Color _TintColor _Intensity _Alpha _AlphaMul _ColorMul _Dissolve _DissolveFactor _DissolveAmount _Cutoff _Cutout _Blend _Glow _GlowIntensity _GlowColor _FxIntensity _MainColor _BaseColor _EmissionColor _Opacity _Fade _Strength _AlphaIntensity _Color2 _MaskIntensity _DissolveIntensity _Transparency _TransparentIntensity _AdditiveIntensity _AlphaFade _AlphaMultiplier _Power _ColorAdd _EdgeSize _FresnelIntensity"
