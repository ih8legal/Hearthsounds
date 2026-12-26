"""Scratch: which numbers of materials no paint asks for, although they aren't the usual ones."""
import collections, multiprocessing, time, traceback
import model_paints
from entrances import Entrances, summons_in
from entrance_show import Show
from card_links import read_tables
from game_files import Game
from game_parts import Parts
from unity_file import Reader
P = U = None; ASKED = collections.defaultdict(set)
_n, _v, _t = model_paints.Stuff.number, model_paints.Stuff.vector, model_paints.Stuff.texture
def number(self, name, default=0): ASKED[self.shader].add(name); return _n(self, name, default)
def vector(self, name, default=model_paints.WHITE): ASKED[self.shader].add(name); return _v(self, name, default)
def texture(self, slot, *a, **k): ASKED[self.shader] |= {slot, slot + "_ST"}; return _t(self, slot, *a, **k)
model_paints.Stuff.number, model_paints.Stuff.vector, model_paints.Stuff.texture = number, vector, texture
STATE = {"_ZWrite", "_Cull", "_CullMode", "_ZTest", "_SrcBlend", "_DstBlend", "_RgbSrcBlend", "_RgbDstBlend", "_AlphaSrcBlend", "_AlphaDstBlend", "_SrcBlendOutline", "_DstBlendOutline", "_Offset1", "_Offset2", "_InvFade", "_QueueOffset"}
def short(v): return tuple(round(x, 2) for x in v) if isinstance(v, (list, tuple)) else round(v, 2)
def work(job):
    n, card = job; out = []; props = {}
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return out, props
        makes = Entrances(P, U); s = Show(P, thing)
        for i, node in enumerate(s.nodes):
            if not node.materials or not (node.mesh or node.system) or not (node.drawn or i in s.visible): continue
            for key in node.materials:
                if not key: continue
                try: m = makes.materials[key]
                except ValueError: continue
                try: model_paints.paint(m, {}, True, [1, 1, 1])
                except Exception as e: out.append((m["shader"], "FAILS " + repr(e)[:60], 0, card, m["tree"]["m_Name"]))
                sh = m["shader"]
                if sh not in props:
                    form = P.tree(P.follow(key[0], m["tree"]["m_Shader"]))["m_ParsedForm"]
                    props[sh] = [(p["m_Name"], p["m_Description"], p["m_DefTexture"]["m_DefaultName"] if p["m_Type"] == 4 else short([p[f"m_DefValue[{i}]"] for i in range(4)]) if p["m_Type"] in (0, 1) else short(p["m_DefValue[0]"])) for p in form["m_PropInfo"]["m_Props"]]
                for name, usual in m["defaults"].items():
                    if name in ASKED[sh] or name in STATE: continue
                    own = m["colors"].get(name) if isinstance(usual, list) else m["floats"].get(name)
                    if own is not None and short(own) != short(usual): out.append((sh, name, short(own), card, m["tree"]["m_Name"]))
                for slot in m["textures"]:
                    if slot not in ASKED[sh] and slot in m["empty"]: out.append((sh, "TEX " + slot, 0, card, m["tree"]["m_Name"]))
                for word in m["keywords"]:
                    if word.startswith("_"): out.append((sh, "WORD " + word, 0, card, m["tree"]["m_Name"]))
    except Exception: out.append(("BAD", traceback.format_exc()[-200:], 0, card, ""))
    P.forget(25)
    return out, props
def main():
    global P, U
    t0 = time.time(); game = Game(); reader = Reader(game); P = Parts(game, reader); U = reader.unity; collectible = read_tables(reader.one("dbf.unity3d")).collectible; by = {n: c for c, n in P.cards.items() if c in collectible}; wanted = {}
    for _, found in reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    jobs = sorted(((x, sorted(c)[0]) for x, c in wanted.items()), key=lambda j: P.where.get(j[0]) or "")
    seen = collections.defaultdict(lambda: [set(), collections.Counter(), collections.Counter()]); props = {}
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for out, some in pool.imap(work, jobs, chunksize=4):
            props |= some
            for sh, name, value, card, material in out: x = seen[sh, name]; x[0].add(card); x[1][value] += 1; x[2][material] += 1
    for (sh, name), (cards, values, materials) in sorted(seen.items(), key=lambda z: (z[0][0], -len(z[1][0]))):
        print("SEEN", len(cards), sh, name, values.most_common(4), list(materials)[:2], sorted(cards)[:4])
    for sh, p in sorted(props.items()):
        if "Common" not in sh: print("PROPS", sh, "; ".join(f"{a} ({b}) {c}" for a, b, c in p if a not in STATE))
    print("ALL", len(jobs), round(time.time() - t0), "s")
