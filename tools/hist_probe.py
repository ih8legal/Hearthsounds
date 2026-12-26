"""Scratch: which colors the materials of each paint program have, in entrances and in diamond cards."""
import collections, multiprocessing, time, traceback
from entrances import Entrances, summons_in
from entrance_show import Show
from diamond_models import Models, Scene, models_in
from card_links import read_tables
from game_files import Game
from game_parts import Parts
from unity_file import Reader
P = U = None
WANT = ("_Color", "_TintColor", "_Intensity", "_ColorMul", "_Alpha", "_LightingBlend")
def short(v): return tuple(round(x, 2) for x in v) if isinstance(v, (list, tuple)) else round(v, 2)
def features(m):
    f = lambda n: m["floats"].get(n, m["defaults"].get(n, 0)); out = []
    if m["shader"].startswith("FX/CommonFX"):
        for n in ("_ClampUV", "_SecondTexClampUV", "_VertexMask", "_FresnelBlend", "_MinAlpha", "_DistanceFadeout", "_UVSet", "_SecondUVSet"):
            if f(n) and not (n == "_FresnelBlend" and not f("_Fresnel")) and not (n == "_SecondTexClampUV" and not f("_SecondTexture")) and not (n == "_MinAlpha" and not f("_Dissolve")): out.append(f"{n}={f(n):.2f}")
        a = f("_AlphaMul") * m["colors"].get("_Color", [1] * 4)[3]
        if a > 1.02: out.append(f"alpha={a:.2f}")
    elif m["shader"] == "Hero/Additive/Additive": out.append(f"tint={short(m['colors'].get('_TintColor', [.5] * 4))} color={short(m['colors'].get('_Color', [1] * 4))}")
    return out
def work(job):
    n, card, kind = job; out = []; mine = []
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return kind, card, out, mine
        makes = (Entrances if kind == "E" else Models)(P, U); s = (Show if kind == "E" else Scene)(P, thing)
        for i, node in enumerate(s.nodes):
            if not node.materials or not (node.mesh or (kind == "E" and node.system)): continue
            if kind == "E" and not (node.drawn or i in s.visible): continue
            for key in node.materials:
                if not key: continue
                try: m = makes.materials[key]
                except ValueError: continue
                for name in WANT:
                    if name in m["empty"]: out.append((m["shader"], name, short((m["colors"] if isinstance(m["defaults"].get(name), list) else m["floats"]).get(name, m["defaults"].get(name)))))
                if m["shader"].startswith("FX/CommonFX"):
                    a = m["floats"].get("_MinAlpha", 0)
                    if a: out.append(("FX/CommonFX", "_MinAlpha with _Dissolve", (round(m["floats"].get("_Dissolve", 0)), short(a))))
                    if m["floats"].get("_FresnelBlend") and "_FRESNEL_ON" in m["keywords"]: out.append(("FX/CommonFX", "added rim", (short(m["colors"].get("_FresnelFrontColor", ())), short(m["colors"].get("_FresnelBorderColor", ())), short(m["floats"].get("_FresnelPower", 0)), short(m["floats"].get("_FresnelBorderColorMultiplier", 0)))))
                x = features(m)
                if x: mine.append(f"{m['tree']['m_Name']}: {' '.join(x)}")
    except Exception: mine.append("BAD " + traceback.format_exc()[-300:])
    P.forget(25)
    return kind, card, out, sorted(set(mine))
def main():
    global P, U
    t0 = time.time(); game = Game(); reader = Reader(game); P = Parts(game, reader); U = reader.unity; tables = read_tables(reader.one("dbf.unity3d")); collectible = tables.collectible; by = {n: c for c, n in P.cards.items() if c in collectible}; wanted = {}; dia = {}
    for _, found in reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    for _, found in reader.many("Card definitions", set(by), P.where, models_in):
        for n, about in found.items(): dia.setdefault(about["model"], []).append(by[n])
    jobs = [(x, sorted(c)[0], "E") for x, c in wanted.items()] + [(x, sorted(c)[0], "D") for x, c in dia.items()]
    jobs = sorted(jobs, key=lambda j: P.where.get(j[0]) or ""); seen = {"E": collections.defaultdict(collections.Counter), "D": collections.defaultdict(collections.Counter)}
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for kind, card, out, mine in pool.imap(work, jobs, chunksize=4):
            for sh, name, value in out: seen[kind][sh, name][value] += 1
            if kind == "D" and mine: print("DIA", card, tables.names.get(card), " | ".join(mine))
    for kind in "ED":
        for (sh, name), values in sorted(seen[kind].items()): print("HIST", kind, sum(values.values()), sh, name, values.most_common(7))
    print("ALL", len(jobs), round(time.time() - t0), "s")
