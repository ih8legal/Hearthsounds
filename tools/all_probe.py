"""Scratch: makes all entrances in several processes, says what is odd, and paints some of them."""
import collections, concurrent.futures, json, math, multiprocessing, numpy, os, pathlib, subprocess, sys, time, traceback
import entr_like, token_like
from PIL import Image, ImageDraw
from card_links import read_tables
from dia import shot
from entr_probe2 import Named
from entrances import summons_in
from game_files import Game
from game_parts import Parts
from unity_file import Reader
P = U = None; OUT = pathlib.Path("/tmp/entr_all"); SERVERS = None
def work(job):
    n, card = job; t = time.time(); makes = Named(P, U)
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return card, "gone"
        made, sounds, voice = makes.entrance(thing); why(card, thing, made); text = json.dumps({"servers": SERVERS} | made, separators=(",", ":")); (OUT / f"{card}.json").write_text(text)
        at = made["card"]["at"]; last = at[-1][1:] if isinstance(at[0], list) else at; seen = made["card"].get("when")
        return card, {"soft": soft(makes), "oldest": sorted(OLDEST), "name": P.tree(thing)["m_Name"], "odd": dict(makes.odd), "unknown": sorted(makes.unknown), "bytes": len(text), "took": round(time.time() - t, 1), "length": made["length"], "lands": made["lands"], "things": len(made["things"]), "textures": len(made["textures"]), "last": last, "seen": seen, "sounds": len(sounds), "voice": voice, "never": seen == [], "area": sum(x[1] * x[2] for x in made["textures"])}
    except Exception: return card, traceback.format_exc()[-700:]
    finally:
        if len(P._files) > 25: P._files.clear()
NAMES = {}; OLDEST = set()
def listen():
    import entrance_show as e
    was = e.OldAnimation.__init__
    def own(self, tree):
        OLDEST.update(one["attribute"] for one in tree.get("m_FloatCurves") or [] if one["classID"] == 21); was(self, tree)
    e.OldAnimation.__init__ = own
def soft(makes):
    for m in makes.materials._known.values():
        if isinstance(m, dict) and m["tree"]["m_Name"].startswith("M_ExarchOthaar_SoftGlow"): return repr((sorted(m["keywords"]), {k: round(v, 2) for k, v in m["floats"].items() if v}, m["colors"], {k: (P.tree(v[0])["m_Name"], P.tree(v[0])["m_TextureFormat"], v[1:]) for k, v in m["textures"].items()}, {k: v for k, v in m.items() if k not in ("tree", "floats", "colors", "textures", "names", "defaults", "keywords")}))[:2600]
def names_of(game, reader, parts):
    """The paths in the prefab of a minion on the board, by their marks."""
    from entrance_show import Show
    from model_motion import crc
    n = "23b7de16184fa8042bf6b734e7ca4d60"; name, root = parts.numbered(n, "GameObject"); f = parts.file(name)
    def walk(place, path):
        t = f.tree(place); NAMES[crc(path)] = path
        tr = next(k["component"]["m_PathID"] for k in t["m_Component"] if f.kind(k["component"]["m_PathID"]) in ("Transform", "RectTransform"))
        for c in f.tree(tr)["m_Children"]:
            g = f.tree(c["m_PathID"])["m_GameObject"]["m_PathID"]; walk(g, (path + "/" if path else "") + f.tree(g)["m_Name"])
    walk(root, ""); print("PATHS", len(NAMES), list(NAMES.values())[:60])
def why(card, thing, made):
    at = made["card"]["at"]; last = at[-1][1:] if isinstance(at[0], list) else at
    if max(abs(a - b) for a, b in zip(last, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0])) < .06: return
    from entrance_show import Show, TRANSFORM, ACTOR, inside_of, posed
    s = Show(P, thing); a = s.actor; r = lambda v: [round(x, 2) for x in v] if v else v
    print("WHY", card, "lands", s.lands, "rests", a.rests, "finished", s.stage.finished, "HELD", [(round(t, 2), above if isinstance(above, str) else s.nodes[above].path, r(own)) for t, (above, own) in a.held][-3:], "PLAYS", [(round(t, 2), round(x.ends - x.begins, 2), x.repeats, {NAMES.get(p, p): [r(v) for v in posed(x, p, x.ends)] for p, k, _ in x.moved() if k == TRANSFORM}) for t, x in a.playing][-2:], "POSES", {k: [(round(t, 2), v) for t, v in ps][-2:] for k, ps in a.poses.items()}, "LAST", r(last), flush=True)
MEASURES = {}
def odd_look(m): return m is not None and (m["late"] >= 6 or m["black"] >= 4 or m["white"] >= 12)
def main(every=4, first=0, cards=None, frames=8, edges=False, show=None):
    global P, U, SERVERS
    t0 = time.time(); OUT.mkdir(exist_ok=True); game = Game(); reader = Reader(game); parts = P = Parts(game, reader); U = reader.unity; SERVERS = game.servers; collectible = read_tables(reader.one("dbf.unity3d")).collectible
    by = {n: card for card, n in parts.cards.items() if card in collectible}; wanted = {}
    for _, found in reader.many("Card definitions", set(by), parts.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    jobs = sorted(((x, sorted(c)[0]) for x, c in wanted.items()), key=lambda j: parts.where.get(j[0]) or ""); jobs = [j for j in jobs if j[1] in cards] if cards else jobs[first::every]
    if edges:
        import fresnel_probe; fresnel_probe.main(parts, by, {x: c for x, c in list(wanted.items())[:220]})
    names_of(game, reader, parts)
    print("JOBS", len(jobs), "of", len(wanted), "for", sum(map(len, wanted.values())), "cards", round(time.time() - t0), "s", flush=True)
    listen()
    with multiprocessing.get_context("fork").Pool(4) as pool: found = pool.map(work, jobs, chunksize=4)
    print("MADE ALL", round(time.time() - t0), "s", flush=True); good = {c: x for c, x in found if isinstance(x, dict)}
    for c, x in found:
        if isinstance(x, str): print("BAD", c, x)
    print("OLDEST", sorted({n for x in good.values() for n in x["oldest"]})); print("SOFT", next((x["soft"] for x in good.values() if x["soft"]), None))
    odd = collections.defaultdict(list)
    for c, x in good.items():
        for k in x["odd"]: odd[k].append(c)
    for k, v in sorted(odd.items(), key=lambda z: -len(z[1])): print("ODD", len(v), k, v[:6])
    for what in ("bytes", "took", "length", "lands", "things", "textures", "area", "sounds"):
        s = sorted((x[what], c) for c, x in good.items()); print(what.upper(), "least", s[0], "middle", s[len(s) // 2], "90 %", s[len(s) * 9 // 10], "most", s[-4:], "all", round(sum(a for a, _ in s)))
    print("NEVER SEEN", [c for c, x in good.items() if x["never"]]); print("NOT AT REST", [(c, [round(v, 2) for v in x["last"]]) for c, x in good.items() if max(abs(a - b) for a, b in zip(x["last"], [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0])) > .06])
    print("GONE AT THE END", [(c, x["seen"]) for c, x in good.items() if x["seen"] and x["seen"][-1][1] < x["length"]]); print("LATE", [(c, x["lands"]) for c, x in good.items() if x["lands"] > 4])
    tokens = token_like.Tokens(token_like.make(game, reader, parts), 260); jobs = [(OUT / f"{c}.json", OUT / f"{c}-played", f"n{frames}") for c in good]
    for i in range(0, len(jobs), 40): entr_like.play(jobs[i:i + 40])
    for c in good:
        try: numpy.save(OUT / f"{c}-token.npy", tokens.picture(c, 8, 8))
        except Exception as e: print("NO TOKEN", c, repr(e)[:80])
    (OUT / "about.json").write_text(json.dumps(good)); print("PLAYED ALL", round(time.time() - t0), "s", flush=True)
    names = list(good); chunks = [names[i:i + 8] for i in range(0, len(names), 8)]
    def paint(some):
        while some:
            r = subprocess.run([sys.executable, "tools/paint_some.py", str(frames), *some], capture_output=True, text=True); text = r.stdout + r.stderr; rest = [l for l in text.splitlines() if not l.startswith(("PAINT", "MEASURE"))]
            for l in r.stdout.splitlines():
                if l.startswith("MEASURE"): print(l); w = l.split(); MEASURES[w[1]] = {a: float(b) for a, b in zip(w[2::2], w[3::2])}
            if rest: print("PAINTING", r.returncode, chr(10).join(rest)[-2500:], flush=True)
            if r.returncode == 0: return
            last = [l.split()[1] for l in r.stdout.splitlines() if l.startswith("PAINT")]; print("CRASHED AT", last[-1:], flush=True); some = some[len(last):] if last else []
    with concurrent.futures.ThreadPoolExecutor(4) as pool: list(pool.map(paint, chunks))
    if show is not None: names = [c for c in names if c in show] + [c for c in names if c not in show and odd_look(MEASURES.get(c))]
    print("SHOWN", " ".join(names)); rows = [Image.open(f) for f in (OUT / f"{c}-row.png" for c in names) if f.exists()]
    for k in range(0, len(rows), 10): sheet(rows[k:k + 10], k // 10)
    print("DONE", len(rows), "rows", round(time.time() - t0), "s")
def sheet(rows, k):
    s = Image.new("RGB", (rows[0].width, 198 * len(rows)))
    for i, r in enumerate(rows): s.paste(r, (0, i * 198))
    shot(f"all-{k:02d}", s, 80)
