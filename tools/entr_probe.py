"""Scratch: makes the entrance files from the real game, and says what is in them."""
import collections, gzip, json, pathlib, sys, time, cProfile, pstats, io
from entrances import read_entrances, Entrances, summons_in
from game_files import Game
FAMOUS = {"King Krush": "CORE_EX1_543", "Ragnaros": "CORE_EX1_298", "Lich King": "ICC_314", "Sargeras": "TTN_960", "Reska": "WW_373", "Krush2": "EX1_543", "Rag2": "EX1_298", "Deathwing": "CORE_EX1_572", "NZoth": "OG_133", "CThun": "OG_280", "Yogg": "OG_134", "Alexstrasza": "CORE_EX1_561", "Kaelthas": "BT_255", "DrBoom": "GVG_110", "Zephrys": "ULD_003", "Reno": "WW_0700", "Imp King": "TOY_529"}
def main():
    t = time.time(); game = Game(); out = pathlib.Path("/tmp/entrances"); out.mkdir(exist_ok=True)
    prof = cProfile.Profile(); prof.enable(); found = read_entrances(game, out); prof.disable()
    s = io.StringIO(); pstats.Stats(prof, stream=s).sort_stats("cumulative").print_stats(28); print("PROFILE", s.getvalue()[:4500])
    print("DONE", len(found["cards"]), "cards", len(set(found["cards"].values())), "files", round(time.time() - t), "s; heard", len(found["sounds"]), "voice", len(found["voice"]))
    raw, small, things, systems, tex, lands, length = [], [], [], [], [], [], []; kinds = collections.Counter()
    for f in out.glob("*.json"):
        b = f.read_bytes(); d = json.loads(b); raw.append(len(b)); small.append(len(gzip.compress(b, 6))); things.append(len(d["things"])); systems.append(sum("system" in x for x in d["things"])); tex.append(len(d["textures"])); lands.append(d["lands"]); length.append(d["length"])
        for x in d["things"]: kinds["particles" if "system" in x else "mesh"] += 1; kinds["moves"] += isinstance(x["at"][0], list); kinds["when"] += "when" in x
    def q(v): v = sorted(v); return [v[int(len(v) * p)] for p in (0, .1, .25, .5, .75, .9, .99)] + [v[-1]]
    print("SIZES", sum(raw) / 1e6, "MB, packed", sum(small) / 1e6, "MB", q(raw), q(small)); print("THINGS", q(things), "SYSTEMS", q(systems), "TEXTURES", q(tex), "LANDS", q(lands), "LENGTH", q(length), kinds)
    for n, c in FAMOUS.items():
        name = found["cards"].get(c)
        if not name: print("FAMOUS", n, c, "none"); continue
        d = json.loads((out / f"{name}.json").read_text()); print("FAMOUS", n, c, name, "things", len(d["things"]), "systems", sum("system" in x for x in d["things"]), "length", d["length"], "lands", d["lands"], "textures", len(d["textures"]), "card", json.dumps(d["card"])[:300], "shake", len(d.get("shake", [])), "heard", found["sounds"].get(name), found["voice"].get(name))
