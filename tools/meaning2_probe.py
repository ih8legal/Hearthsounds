"""Scratch: what a mask's color says, whether textures are swapped before or after they move, and why some glows stay."""
import collections, json, multiprocessing, time, traceback
import numpy as np
from entrances import Entrances, summons_in, AFTER
from entrance_show import Show, LONGEST
from card_links import read_tables
from dia import Dia
from model_motion import crc, RENDERERS
P = U = D = None
def along(im, word):
    a = im.astype(float) / 255; v = a[..., 0] if word.endswith("RGBR") else a[..., 3] if word.endswith("AAAA") else a[..., :3].mean(2) * (1 if word.endswith("MAKEBW") else a[..., 3])
    du, dv = abs(np.diff(v, axis=1)).mean() * v.shape[1], abs(np.diff(v, axis=0)).mean() * v.shape[0]; return du / max(dv, 1e-6)
def work(job):
    n, card = job; masks, rolls, soft = collections.Counter(), collections.Counter(), {}
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return card, masks, rolls, soft
        makes = Entrances(P, U); s = Show(P, thing); known = {}
        for i, node in enumerate(s.nodes):
            for piece, key in enumerate(node.materials or ()):
                if not key: continue
                try: m = makes.materials[key]
                except ValueError: continue
                name = m["tree"]["m_Name"]
                if name in known or not m["shader"].startswith("FX/CommonFX"): continue
                known[name] = 1; f = lambda k: m["floats"].get(k, m["defaults"].get(k, 0)); words = m["keywords"]; g = lambda k, d: m["colors"].get(k, d)
                if "_SECONDTEXTURE_MASK" in words: c = g("_Color2", [1, 1, 1, 1]); masks["mask", max(c[:3]) == 0, round(c[3], 1), min(f("_ColorMul2"), 2) if f("_ColorMul2") in (0, 1) else "other"] += 1
                if "_SECONDTEXTURE_ADD" in words: c = g("_Color2", [1, 1, 1, 1]); masks["add", max(c[:3]) == 0, round(c[3], 1), f("_ColorMul2") if f("_ColorMul2") in (0, 1) else "other"] += 1
                for slot, swap, kind, speed in (("_MainTex", "_SwapUV", "_TEXTURETYPE_", g("_ScrollingSpeed", [0] * 4) if "_SCROLLING_ON" in words else [0] * 4), ("_SecondTex", "_SecondTexSwapUV", "_SECONDTEXTURETYPE_", g("_SecondTexSpeed_NoiseForce", [0] * 4) if any(w in words for w in ("_SECONDTEXTURE_MASK", "_SECONDTEXTURE_ADD", "_SECONDTEXTURE_NOISEUV")) else [0] * 4)):
                    x, y = abs(speed[0]), abs(speed[1])
                    if slot not in m["textures"] or max(x, y) < .05 or min(x, y) > .25 * max(x, y): continue
                    which = m["textures"][slot][0]; r = along(D.tex(which)["image"], next((w for w in words if w.startswith(kind)), kind + "RGBA"))
                    if .6 < r < 1.7: continue
                    rolls[slot, "swapped" if f(swap) else "as it is", "moves along the streaks" if (x > y) == (r < 1) else "moves across"] += 1
                if name.startswith("M_ExarchOthaar_SoftGlow"): soft[name] = json.dumps({"words": words, "floats": {k: round(v, 3) for k, v in m["floats"].items()}, "colors": m["colors"], "tex": {k: (P.tree(v[0])["m_Name"], P.tree(v[0])["m_TextureFormat"], v[1:]) for k, v in m["textures"].items()}, "state": str(m.get("state") or m.get("blend"))[:300], "keys": sorted(m)})
        if card in LOOK:
            for i, node in enumerate(s.nodes):
                if not any(w in node.path for w in LOOK[card]) or not node.materials: continue
                for piece, key in enumerate(node.materials):
                    if not key: continue
                    m = makes.materials[key]; names = {crc(k) & 0x0FFFFFFF: k for k in m["names"]}; rows = [(round(t, 2), s.shows(i, t), {k: {a: round(float(b), 2) for a, b in v.items()} for k, v in (s.material(i, piece, m, t) or {}).items()}) for t in np.linspace(0, min(LONGEST, s.lands + AFTER), 9)]
                    moved = [(node.path, s.nodes[j].path, a.name if hasattr(a, "name") else "?", kind, names.get(what & 0x0FFFFFFF, hex(what)), what >> 28) for j in s._up(i) for a in [a for _, a in s.started.get(j, ())] + [a for _, a in s.timeline.animations.get(j, ())] for where, kind, what in a.moved() if where == crc(node.path[len(s.nodes[j].path):].strip("/"))]
                    soft[f"{card} {node.path} {piece}"] = f"{m['tree']['m_Name']} [{m['shader']}] {m['keywords']} FLOATS { {k: round(v, 2) for k, v in m['floats'].items() if k in m['names']} } COLORS { {k: v for k, v in m['colors'].items() if k in m['names']} }\n     ROWS {rows}\n     MOVED {moved} LANDS {s.lands}"
    except Exception: soft["BAD"] = traceback.format_exc()[-400:]
    P.forget(12); D._tex.clear()
    return card, masks, rolls, soft
LOOK = {"EX1_350": ["SummonGlow"], "CFM_685": ["Glow", "Root"], "CFM_807": ["SummonGlow"], "BE_055": ["moke", "Ring"], "GDB_234": [""], "CATA_591": ["Ring", "ring"]}
def main():
    global P, U, D
    t0 = time.time(); D = Dia(); P = D.parts; U = D.reader.unity; collectible = read_tables(D.reader.one("dbf.unity3d")).collectible; by = {n: c for c, n in P.cards.items() if c in collectible}; wanted = {}
    for _, found in D.reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    everything = sorted(((x, next((k for k in c if k in LOOK), sorted(c)[0])) for x, c in wanted.items()), key=lambda j: P.where.get(j[0]) or ""); jobs = [j for n, j in enumerate(everything) if n % 2 or j[1] in LOOK or j[1] in ("CATA_155", "JAIL_430", "TLC_106")]
    masks, rolls = collections.Counter(), collections.Counter(); told = {}
    with multiprocessing.get_context("fork").Pool(3) as pool:
        for card, a, b, soft in pool.imap(work, jobs, chunksize=4):
            masks += a; rolls += b
            for k, v in soft.items(): told.setdefault(k, (card, v)) if k != "BAD" else print("BAD", card, v)
    for k, v in masks.most_common(40): print("COLOR", v, k)
    for k, v in sorted(rolls.items()): print("ROLL", v, k)
    for k, v in told.items(): print("TOLD", k, "|", *v)
    print("ALL", round(time.time() - t0), "s")
