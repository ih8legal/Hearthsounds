"""Scratch: when does something dissolve? Compares where the factor ends with what the textures have."""
import collections, multiprocessing, time, traceback
import numpy as np
from entrances import Entrances, summons_in, AFTER
from entrance_show import Show, LONGEST
from card_links import read_tables
from dia import Dia
P = U = D = None
def channel(im, word):
    a = im.astype(np.float32) / 255; return a[..., 0] if word.endswith("RGBR") else a[..., 3] if word.endswith(("AAAA", "RGBA")) else a[..., :3] @ np.array((.299, .587, .114), np.float32)
def linear(x): return np.where(x < .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def work(job):
    n, card = job; rows = []
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return card, rows
        makes = Entrances(P, U); s = Show(P, thing); length = min(LONGEST, s.lands + AFTER); seen = set()
        for i, node in enumerate(s.nodes):
            if not node.materials or not (node.mesh or node.system) or not (node.drawn or i in s.visible) or not s.changes(i): continue
            for piece, key in enumerate(node.materials):
                if not key: continue
                try: m = makes.materials[key]
                except ValueError: continue
                if not m["shader"].startswith("FX/CommonFX"): continue
                words = m["keywords"]; how = "second" if "_DISSOLVE_SECONDALPHA" in words else "main" if "_DISSOLVE_MAINALPHA" in words else None; name = m["tree"]["m_Name"]
                if not how or name in seen: continue
                at = [s.material(i, piece, m, t).get("_DissolveFactor") for t in np.linspace(0, length - .01, 24)]; f = lambda k: m["floats"].get(k, m["defaults"].get(k, 0))
                if at[-1] is None or at[-1] < max(x for x in at if x is not None) - .01 or at[-1] - min(x for x in at if x is not None) < .1: continue
                seen.add(name); last = s.material(i, piece, m, length - .01); word = lambda k: next((w for w in words if w.startswith(k)), k + "RGBA"); stat = lambda slot, k: channel(D.tex(m["textures"][slot][0])["image"], word(k)) if slot in m["textures"] else None
                main, second = stat("_MainTex", "_TEXTURETYPE_"), stat("_SecondTex", "_SECONDTEXTURETYPE_"); p = lambda x: None if x is None else [round(float(np.percentile(x, q)), 2) for q in (50, 95, 99.5)]
                color = last.get("_Color", {}); alpha = color.get(3) if isinstance(color, dict) else color[3]; mul = last.get("_AlphaMul", f("_AlphaMul"))
                rows.append((how, next((w[15:] for w in words if w.startswith("_SECONDTEXTURE_")), ""), round(float(at[-1]), 2), round(f("_DissolveSmoothness"), 2), round(f("_MinAlpha"), 2), p(main), p(second), None if alpha is None else round(float(alpha), 2), round(float(mul), 2), s.shows(i, length - .01), name[:40]))
    except Exception: rows.append(("BAD", traceback.format_exc()[-300:]))
    P.forget(12); D._tex.clear()
    return card, rows
def main():
    global P, U, D
    t0 = time.time(); D = Dia(); P = D.parts; U = D.reader.unity; collectible = read_tables(D.reader.one("dbf.unity3d")).collectible; by = {n: c for c, n in P.cards.items() if c in collectible}; wanted = {}
    for _, found in D.reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    jobs = sorted(((x, sorted(c)[0]) for x, c in wanted.items()), key=lambda j: P.where.get(j[0]) or "")
    with multiprocessing.get_context("fork").Pool(3) as pool: found = pool.map(work, jobs, chunksize=4)
    for c, rows in found:
        for r in rows: print("FADE", c, *r)
    print("ALL", round(time.time() - t0), "s")
