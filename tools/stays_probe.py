"""Scratch: which numbers of materials change without any paint asking for them, and what is still there at the end."""
import collections, json, math, multiprocessing, sys, time, traceback
import model_paints
from entrances import Entrances, summons_in, AFTER, moments
from entrance_show import Show, LONGEST
from card_links import read_tables
from game_files import Game
from game_parts import Parts
from unity_file import Reader
P = U = None; ASKED = collections.defaultdict(set)
_n, _v, _t, _p = model_paints.Stuff.number, model_paints.Stuff.vector, model_paints.Stuff.texture, model_paints.Stuff.is_nothing
def number(self, name, default=0): ASKED[self.shader].add(name); return _n(self, name, default)
def vector(self, name, default=model_paints.WHITE): ASKED[self.shader].add(name); return _v(self, name, default)
def texture(self, slot, *a, **k): ASKED[self.shader] |= {slot, slot + "_ST"}; return _t(self, slot, *a, **k)
model_paints.Stuff.number, model_paints.Stuff.vector, model_paints.Stuff.texture = number, vector, texture
def short(v): return [round(x, 3) for x in v.values()] if isinstance(v, dict) else [round(x, 3) for x in v] if isinstance(v, (list, tuple)) else round(v, 3)
def work(job):
    n, card, wanted = job; out, lines = collections.defaultdict(lambda: [0, []]), []
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return {}, []
        makes = Entrances(P, U); made, *_ = makes.entrance(thing); s = Show(P, thing); length = min(LONGEST, s.lands + AFTER); times = [t for t in moments(length)][::3]
        for i, node in enumerate(s.nodes):
            if not node.materials or not (node.mesh or node.system) or not (node.drawn or i in s.visible): continue
            seen = s.seen(i, length)
            if seen == []: continue
            for piece, key in enumerate(node.materials):
                if not key: continue
                try: m = makes.materials[key]
                except ValueError: continue
                rows = [s.material(i, piece, m, t) for t in times]; names = {k for r in rows for k in r}
                changing = {k: [short(r[k]) if k in r else None for r in rows] for k in names}; changing = {k: v for k, v in changing.items() if any(x != v[0] for x in v)}
                try: model_paints.paint(m, rows[0], True, [1, 1, 1])
                except Exception: pass
                for k in changing:
                    if k not in ASKED[m["shader"]]: o = out[m["shader"], k]; o[0] += 1; o[1].append(card)
                if wanted:
                    stays = (not node.system and (seen is None or seen[-1][1] >= length - .1)) or (node.system and any(g > length - .3 for *_, g in s.runs(i)))
                    lines.append(f"{'STAYS' if stays else 'goes '} {card} {i} {node.path[-60:]!r} {m['tree']['m_Name']} [{m['shader']}] blend {[int(b['val']) if b.get('name') in (None, '', '<noninit>') else b['name'] for b in m['blend'][:2]]} {'system' if node.system else 'mesh'} seen {seen} CHANGES " + json.dumps({('' if k in ASKED[m['shader']] else '*') + k: v[::max(1, len(v) // 8)] for k, v in changing.items()})[:900] + " HAS " + json.dumps({k: short(v) for k, v in m["floats"].items() if m["defaults"].get(k) is None or abs(v - m["defaults"][k]) > 1e-3 if not isinstance(m["defaults"].get(k), list)} | {k: short(v) for k, v in m["colors"].items() if k in m["defaults"]})[:700] + " TEX " + json.dumps({k: [P.tree(v[0])["m_Name"], P.tree(v[0])["m_TextureFormat"], v[1], v[2]] for k, v in m["textures"].items() if k in m["empty"]})[:500])
    except Exception: lines.append(f"BAD {card} {traceback.format_exc()[-400:]}")
    P.forget(25)
    return {k: v for k, v in out.items()}, lines
def main(cards, every=1):
    global P, U
    t0 = time.time(); game = Game(); reader = Reader(game); P = Parts(game, reader); U = reader.unity; collectible = read_tables(reader.one("dbf.unity3d")).collectible; by = {n: c for c, n in P.cards.items() if c in collectible}; wanted = {}
    for _, found in reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    jobs = sorted(((x, sorted(c)[0], bool({*c} & cards)) for x, c in wanted.items()), key=lambda j: P.where.get(j[0]) or ""); jobs = [j for i, j in enumerate(jobs) if j[2] or i % every == 0]
    all_ = collections.defaultdict(lambda: [0, []])
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for out, lines in pool.imap(work, jobs, chunksize=4):
            for k, (n, c) in out.items(): all_[k][0] += n; all_[k][1] += c
            for l in lines: print(l, flush=True)
    for (shader, name), (n, c) in sorted(all_.items(), key=lambda z: -len({*z[1][1]})): print("UNREAD", len({*c}), "cards", n, "times", shader, name, sorted({*c})[:6])
    print("ALL", round(time.time() - t0), "s")
