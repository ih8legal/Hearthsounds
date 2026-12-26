"""Scratch: how the edges of things are lit, what "min alpha" goes with, and textures that darken."""
import collections, multiprocessing, time, traceback
from PIL import Image
from entrances import Entrances, summons_in
from entrance_show import Show
from card_links import read_tables
from dia import Dia, shot
P = U = D = None
def short(v): return [round(x, 2) for x in v] if isinstance(v, (list, tuple)) else round(v, 2) if v is not None else v
def work(job):
    n, card = job; out = {}; dark = {}
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return card, out, dark
        makes = Entrances(P, U); s = Show(P, thing)
        for i, node in enumerate(s.nodes):
            if not node.materials or not (node.mesh or node.system) or not (node.drawn or i in s.visible): continue
            for key in node.materials:
                if not key: continue
                try: m = makes.materials[key]
                except ValueError: continue
                f = lambda k: short(m["floats"].get(k, m["defaults"].get(k))); c = lambda k: short(m["colors"].get(k, m["defaults"].get(k))); name = m["tree"]["m_Name"]
                if m["shader"].startswith("FX/CommonFX"):
                    kinds = sorted(w[1:] for w in m["keywords"] if w.startswith(("_TEXTURETYPE", "_COLORING", "_SECONDTEXTURE_", "_DISSOLVE", "_FRESNEL", "_VERTEX", "_DISTANCE")) and not w.endswith("NONE"))
                    blend = [round(m["floats"].get(k, m["defaults"].get(k, 0))) for k in ("_SrcBlendOutline", "_DstBlendOutline")]
                    if "_FRESNEL_ON" in m["keywords"] and (f("_FresnelBlend") or hash(name) % 7 == 0):
                        out[name] = f"{'ADD' if f('_FresnelBlend') else 'MUL'} front {c('_FresnelFrontColor')} x{f('_FresnelFrontColorMultiplier')} side {c('_FresnelBorderColor')} x{f('_FresnelBorderColorMultiplier')} power {f('_FresnelPower')} | color {c('_Color')} x{f('_ColorMul')} a{f('_AlphaMul')} +{f('_ColorAdd')} | {blend} {' '.join(kinds)} | {'system' if node.system else 'mesh'} {m['textures'].get('_MainTex') and P.tree(m['textures']['_MainTex'][0])['m_Name']}"
                    if f("_MinAlpha") and round(f("_Dissolve") or 0): out[name + " MIN"] = f"MINALPHA {f('_MinAlpha')} dissolve {round(f('_Dissolve'))} {f('_DissolveFactor')} {f('_DissolveSmoothness')} | color {c('_Color')} x{f('_ColorMul')} a{f('_AlphaMul')} | {blend} {' '.join(kinds)} | {'system' if node.system else 'mesh'} {m['textures'].get('_MainTex') and P.tree(m['textures']['_MainTex'][0])['m_Name']}"
                elif m["shader"] in ("Hero/Multiply/Multiply", "Hero/Particle/Particle Multiply", "Hero/Multiply/Multiply_AlphaFade", "Hero/Diffuse/DiffuseColor", "Hero/Unlit/Unlit_TextureColor") and m["textures"].get("_MainTex"):
                    t = m["textures"]["_MainTex"][0]; dark[f"{m['shader']} {name}"] = (t, c("_Color"), [int(b["val"]) for b in m["blend"][:2]])
    except Exception: out["BAD " + card] = traceback.format_exc()[-300:]
    P.forget(25)
    return card, out, dark
def main():
    global P, U, D
    t0 = time.time(); D = Dia(); P = D.parts; U = D.reader.unity; collectible = read_tables(D.reader.one("dbf.unity3d")).collectible; by = {n: c for c, n in P.cards.items() if c in collectible}; wanted = {}
    for _, found in D.reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    jobs = sorted(((x, sorted(c)[0]) for x, c in wanted.items()), key=lambda j: P.where.get(j[0]) or ""); seen = {}; cards = collections.defaultdict(list); darks = {}
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for card, out, dark in pool.imap(work, jobs, chunksize=4):
            for k, v in out.items(): seen[k] = v; cards[k].append(card)
            for k, v in dark.items(): darks[k] = v; cards[k].append(card)
    for k, v in sorted(seen.items()): print("RIM", k, "|", v, "|", cards[k][:3])
    pictures = {}
    for k, (t, color, blend) in sorted(darks.items()):
        try:
            if t not in pictures: x = D.tex(t); pictures[t] = (P.tree(t)["m_Name"], P.tree(t)["m_TextureFormat"], Image.fromarray(x["image"]).convert("RGBA").resize((96, 96)), [round(float(v)) for v in x["image"].reshape(-1, 4).mean(0)])
            print("DARK", k, color, blend, pictures[t][0], pictures[t][1], "mean", pictures[t][3], "corner", pictures[t][2].getpixel((1, 1)), "middle", pictures[t][2].getpixel((48, 48)), cards[k][:4])
        except Exception as e: print("DARK", k, color, blend, "no picture", repr(e)[:80])
    print("ALL", round(time.time() - t0), "s")
