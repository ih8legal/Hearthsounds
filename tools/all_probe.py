"""Scratch: makes all entrances in several processes, says what is odd, and paints some of them."""
import collections, json, math, multiprocessing, os, pathlib, sys, time, traceback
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
        made, sounds, voice = makes.entrance(thing); text = json.dumps({"servers": SERVERS} | made, separators=(",", ":")); (OUT / f"{card}.json").write_text(text)
        at = made["card"]["at"]; last = at[-1][1:] if isinstance(at[0], list) else at; seen = made["card"].get("when")
        return card, {"name": P.tree(thing)["m_Name"], "odd": dict(makes.odd), "unknown": sorted(makes.unknown), "bytes": len(text), "took": round(time.time() - t, 1), "length": made["length"], "lands": made["lands"], "things": len(made["things"]), "textures": len(made["textures"]), "last": last, "seen": seen, "sounds": len(sounds), "voice": voice, "never": seen == [], "area": sum(x[1] * x[2] for x in made["textures"])}
    except Exception: return card, traceback.format_exc()[-700:]
    finally:
        if len(P._files) > 25: P._files.clear()
def main(every=4, first=0, cards=None, frames=8, edges=False):
    global P, U, SERVERS
    t0 = time.time(); OUT.mkdir(exist_ok=True); game = Game(); reader = Reader(game); parts = P = Parts(game, reader); U = reader.unity; SERVERS = game.servers; collectible = read_tables(reader.one("dbf.unity3d")).collectible
    by = {n: card for card, n in parts.cards.items() if card in collectible}; wanted = {}
    for _, found in reader.many("Card definitions", set(by), parts.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    jobs = sorted(((x, sorted(c)[0]) for x, c in wanted.items()), key=lambda j: parts.where.get(j[0]) or ""); jobs = [j for j in jobs if j[1] in cards] if cards else jobs[first::every]
    if edges:
        import fresnel_probe; fresnel_probe.main(parts, by, {x: c for x, c in list(wanted.items())[:220]})
    print("JOBS", len(jobs), "of", len(wanted), "for", sum(map(len, wanted.values())), "cards", round(time.time() - t0), "s", flush=True)
    with multiprocessing.get_context("fork").Pool(4) as pool: found = pool.map(work, jobs, chunksize=4)
    print("MADE ALL", round(time.time() - t0), "s", flush=True); good = {c: x for c, x in found if isinstance(x, dict)}
    for c, x in found:
        if isinstance(x, str): print("BAD", c, x)
    odd = collections.defaultdict(list)
    for c, x in good.items():
        for k in x["odd"]: odd[k].append(c)
    for k, v in sorted(odd.items(), key=lambda z: -len(z[1])): print("ODD", len(v), k, v[:6])
    for what in ("bytes", "took", "length", "lands", "things", "textures", "area", "sounds"):
        s = sorted((x[what], c) for c, x in good.items()); print(what.upper(), "least", s[0], "middle", s[len(s) // 2], "90 %", s[len(s) * 9 // 10], "most", s[-4:], "all", round(sum(a for a, _ in s)))
    print("NEVER SEEN", [c for c, x in good.items() if x["never"]]); print("NOT AT REST", [(c, [round(v, 2) for v in x["last"]]) for c, x in good.items() if max(abs(a - b) for a, b in zip(x["last"], [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0])) > .06])
    print("GONE AT THE END", [(c, x["seen"]) for c, x in good.items() if x["seen"] and x["seen"][-1][1] < x["length"]]); print("LATE", [(c, x["lands"]) for c, x in good.items() if x["lands"] > 4])
    tokens = token_like.Tokens(token_like.make(game, reader, parts), 260); jobs = [(OUT / f"{c}.json", OUT / f"{c}-played", f"n{frames}") for c in good]; 
    for i in range(0, len(jobs), 40): entr_like.play(jobs[i:i + 40])
    print("PLAYED ALL", round(time.time() - t0), "s", flush=True); s = entr_like.Shower(size=(170, 196), wide=8.0); rows = []; k = 0
    for path, played, _ in jobs:
        c = path.stem
        try:
            try: look = tokens.picture(c, 8, 8)
            except Exception: look = None
            fr = s.frames(path, str(played), token=look); row = Image.new("RGB", (170 * frames, 196)); d = ImageDraw.Draw(row)
            for i, (t, im) in enumerate(fr): row.paste(im, (i * 170, 0)); d.text((i * 170 + 3, 2), f"{t:.1f}", (255, 255, 255))
            d.text((3, 182), f"{c} {good[c]['name'][:40]} lands {good[c]['lands']}", (255, 255, 255)); rows.append(row)
        except Exception: traceback.print_exc()
        if len(rows) == 10: sheet(rows, k); k += 1; rows = []
    if rows: sheet(rows, k)
    print("DONE", round(time.time() - t0), "s")
def sheet(rows, k):
    s = Image.new("RGB", (rows[0].width, 198 * len(rows)))
    for i, r in enumerate(rows): s.paste(r, (0, i * 198))
    shot(f"all-{k:02d}", s, 80)
