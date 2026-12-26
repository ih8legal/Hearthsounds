"""Scratch: which things are still there at the end of an entrance, or black, or have hard edges, and what they are made of."""
import concurrent.futures, json, multiprocessing, pathlib, subprocess, sys, time, traceback
import numpy as np
import entr_like, model_paints
from card_links import read_tables
from entr_probe2 import Named
from entrance_show import Show
from entrances import summons_in
from game_files import Game
from game_parts import Parts
from model_motion import crc, RENDERERS
from unity_file import Reader
P = U = None; OUT = pathlib.Path("/tmp/entr_all"); SERVERS = None
def last_of(v):
    if isinstance(v, dict): return {k: last_of(x) for k, x in v.items()}
    if isinstance(v, list) and v and isinstance(v[0], list): return ["ends", *[round(x, 2) for x in v[-1][1:]]]
    if isinstance(v, list): return [round(x, 2) if isinstance(x, float) else x for x in v]
    return v
def work(job):
    n, card = job; makes = Named(P, U); info = {}
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return card, None, "gone"
        made, *_ = makes.entrance(thing); (OUT / f"{card}.json").write_text(json.dumps({"servers": SERVERS} | made, separators=(",", ":"))); s = Show(P, thing); known = {}
        for i, node in enumerate(s.nodes):
            if not node.materials: continue
            mats = []
            for key in node.materials:
                if not key: continue
                try: m = makes.materials[key]
                except ValueError: continue
                names = {crc(k) & 0x0FFFFFFF: k for k in m["names"]}; known |= names; lost = set()
                for j in s._up(i):
                    for a in [a for _, a in s.started.get(j, ())] + list(a for _, a in s.timeline.animations.get(j, ())):
                        for where, kind, what in a.moved():
                            if kind in RENDERERS and what != crc("m_Enabled") and (what & 0x0FFFFFFF) not in names and where == crc(node.path[len(s.nodes[j].path):].strip("/")): lost.add(what & 0x0FFFFFFF)
                tex = {k: (P.tree(v[0])["m_Name"], P.tree(v[0])["m_TextureFormat"], [round(x, 2) for x in (*v[1], *v[2])]) for k, v in m["textures"].items() if k != "_LookupTex"}
                words = " ".join(sorted(w[1:].replace("SECONDTEXTURE", "2ND").replace("TEXTURETYPE", "T") for w in m["keywords"] if w.startswith("_") and not w.endswith("NONE")))
                floats = {k: round(v, 2) for k, v in m["floats"].items() if k in model_paints_asked(m)}
                mats.append(f"{m['tree']['m_Name']} [{m['shader']}] {words} LOST {sorted(lost)} TEX {tex} NUM {floats}")
            info[node.path] = mats
        return card, info, None
    except Exception: return card, None, traceback.format_exc()[-500:]
    finally:
        if len(P._files) > 25: P._files.clear()
def model_paints_asked(m): return {k for k in m["floats"] if any(w in k for w in ("Mul", "Intensity", "Alpha", "Add", "Fresnel", "Light", "Dissolve", "Clamp", "Blend", "Vertex", "Fade", "Premul"))} - {k for k, v in m["floats"].items() if v == m["defaults"].get(k)}
def main(cards):
    global P, U, SERVERS
    t0 = time.time(); OUT.mkdir(exist_ok=True); game = Game(); reader = Reader(game); P = Parts(game, reader); U = reader.unity; SERVERS = game.servers; by = {n: c for c, n in P.cards.items() if c in cards}; wanted = {}
    for _, found in reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(by[n])
    with multiprocessing.get_context("fork").Pool(4) as pool: found = pool.map(work, [(x, c[0]) for x, c in wanted.items()], chunksize=1)
    good = [(c, i) for c, i, e in found if i is not None]
    for c, i, e in found:
        if i is None: print("BAD", c, e)
    entr_like.play([(OUT / f"{c}.json", OUT / f"{c}-played", "n8") for c, _ in good]); print("PLAYED ALL", round(time.time() - t0), flush=True)
    (OUT / "info.json").write_text(json.dumps(dict(good)))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (c, _), r in zip(good, pool.map(lambda x: subprocess.run([sys.executable, "tools/culprit_probe.py", x[0]], capture_output=True, text=True), good)):
            print(r.stdout, end="")
            if r.returncode: print("CRASHED", c, r.returncode, r.stderr[-300:])
    print("DONE", round(time.time() - t0), "s")
def one(card):
    info = json.loads((OUT / "info.json").read_text())[card]; path = OUT / f"{card}.json"; d = json.loads(path.read_text()); p = json.loads((OUT / f"{card}-played.json").read_text()); s = entr_like.Shower(size=(170, 196), wide=8.0); (pathlib.Path("/tmp") / f"{card}.bin").write_bytes((OUT / f"{card}-played.bin").read_bytes())
    s.load(path); s.load = lambda _: None; s.keep = True
    for i, t in enumerate(d["things"]):
        frames = [{**f, "card": None, "draws": [x for x in f["draws"] if x["thing"] == i]} for f in p["frames"]]; pathlib.Path(f"/tmp/{card}.json").write_text(json.dumps({**p, "frames": frames})); s.frames(path, f"/tmp/{card}"); rows = []
        for f, im in zip(frames, s.raw):
            if not f["draws"]: rows.append(None); continue
            a = im[..., 3]
            solid = (a > .6) & (im[..., :3].max(2) < .06); edge = 0
            if a.max() > .1: big = a > .12; edge = float((abs(np.diff(a, axis=1)) > .12).any(0).sum() > 0) and max(int((abs(np.diff(a, axis=1)) > .1).sum(0).max()), int((abs(np.diff(a, axis=0)) > .1).sum(1).max()))
            rows.append([round(float((a > .15).mean()) * 100, 1), round(float(solid.mean()) * 100, 1), edge])
        end = rows[-1]; why = []
        if end and end[0] >= .7: why.append("STAYS")
        if any(r and r[1] >= .25 for r in rows): why.append("BLACK")
        if any(r and r[2] >= 26 for r in rows): why.append("EDGES")
        if not why: continue
        about = t.get("about") or ["?"]; paint = {k: last_of(v) for k, v in t["paint"].items()}; own = next((x for k, v in info.items() for x in v if len(about) > 1 and k.split("/")[-1] == about[0] and x.startswith(about[1] + " [")), None)
        print(card, "/".join(why), i, about, "blend", t.get("blend"), "COVER", [r and r[0] for r in rows], "BLACK", [r and r[1] for r in rows], "EDGE", [r and r[2] for r in rows], "\n   PAINT", json.dumps({k: v for k, v in paint.items() if k not in ("points", "ready")})[:560], "\n   MADE", str(own)[:520], ("\n   CLOUD " + json.dumps({k: v for k, v in (t.get("particles") or t.get("cloud") or t.get("system") or {}).items() if k in ("color", "fades", "life", "sheet")})[:500]) if any(k in t for k in ("particles", "cloud", "system")) else "")
if __name__ == "__main__": one(sys.argv[1])
