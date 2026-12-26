"""Scratch: makes a few entrances and paints them."""
import json, pathlib, sys, time, traceback, collections
from dia import shot
from entrances import Entrances, summons_in
from card_links import read_tables
from game_files import Game
from game_parts import Parts
from unity_file import Reader
import entr_like
CARDS = {"KingKrush": "CORE_EX1_543", "Ragnaros": "CORE_EX1_298", "LichKing": "ICC_314", "Sargeras": "TTN_960", "Reska": "WW_373", "Deathwing": "CORE_EX1_572"}
def main(cards=CARDS, frames=12, wide=8.0):
    t = time.time(); game = Game(); reader = Reader(game); parts = Parts(game, reader); wanted = {}
    numbers = {n for n, c in parts.cards.items() if c in cards.values()}; print("NUMBERS", {n: parts.cards[n] for n in numbers}, [parts.where.get(n) for n in numbers])
    for _, found in reader.many("Card definitions", numbers, parts.where, summons_in): wanted |= {parts.cards[n]: e for n, e in found.items()}
    print("WANTED", wanted)
    makes = Entrances(parts, reader.unity); jobs = []; out = pathlib.Path("/tmp/entr"); out.mkdir(exist_ok=True)
    for name, c in cards.items():
        n = wanted.get(c)
        if not n: print("NONE", name, c); continue
        thing = parts.numbered(n, "GameObject"); a = time.time()
        try: made, sounds, voice = makes.entrance(thing)
        except Exception: traceback.print_exc(); continue
        (out / f"{name}.json").write_text(json.dumps({"servers": game.servers} | made)); jobs.append((out / f"{name}.json", out / name, f"n{frames}"))
        k = collections.Counter("particles" if "system" in x else "mesh" for x in made["things"]); print("MADE", name, parts.tree(thing)["m_Name"], round(time.time() - a, 1), "s", (out / f"{name}.json").stat().st_size, "bytes", dict(k), "length", made["length"], "lands", made["lands"], "textures", len(made["textures"]), "sounds", sounds, "voice", voice, "card", json.dumps(made["card"])[:400])
    print("ODD", makes.odd.most_common(40)); print("UNKNOWN", makes.unknown); entr_like.play(jobs); s = entr_like.Shower(wide=wide)
    for path, played, _ in jobs:
        try: shot(played.name, entr_like.sheet(s.frames(path, str(played)), 6, played.name), 82)
        except Exception: traceback.print_exc()
    print("ALL", round(time.time() - t), "s")
