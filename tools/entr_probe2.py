"""Scratch: makes a few entrances and paints them."""
import json, pathlib, sys, time, traceback, collections
from dia import shot
from entrances import Entrances, summons_in
from card_links import read_tables
from game_files import Game
from game_parts import Parts
from unity_file import Reader
import entr_like
class Named(Entrances):
    """Says what everything is called."""
    def _made(self, show, i, piece, key, times):
        made = super()._made(show, i, piece, key, times)
        if made: q = self.materials[key]; made["about"] = [show.nodes[i].name, q["tree"]["m_Name"], q["shader"]]; made["q"] = [q["queue"], show.nodes[i].order]
        return made
CARDS = {"KingKrush": "CORE_EX1_543", "Ragnaros": "CORE_EX1_298", "LichKing": "ICC_314", "Sargeras": "TTN_960", "Reska": "WW_373", "Deathwing": "CORE_EX1_572"}
def main(cards=CARDS, frames=12, wide=8.0, apart=()):
    t = time.time(); game = Game(); reader = Reader(game); parts = Parts(game, reader); wanted = {}
    numbers = {n: c for c, n in parts.cards.items() if c in cards.values()}
    for _, found in reader.many("Card definitions", set(numbers), parts.where, summons_in): wanted |= {numbers[n]: e for n, e in found.items()}
    print("WANTED", wanted)
    makes = Named(parts, reader.unity); jobs = []; out = pathlib.Path("/tmp/entr"); out.mkdir(exist_ok=True)
    for name, c in cards.items():
        n = wanted.get(c)
        if not n: print("NONE", name, c); continue
        thing = parts.numbered(n, "GameObject"); a = time.time()
        try:
            from diamond_models import Scene
            from entrance_show import Show
            sh = Show(parts, thing)
            for i, node in enumerate(sh.nodes):
                if any(w in node.path.split("/")[-1] for w in ("MinionTest", "Card_Play_Ally", "Card_InPlay_Ally", "OnToken", "TokenRoot", "Token_Root", "Token Root")):
                    m = sh.at(i, sh.lands); print("NODE", name, node.path[-90:], "active", node.active, "shown", [round(t, 2) for t in (0.2, 0.8, 1.4, 2) if sh.shows(i, t)], "size", [round((m[k] ** 2 + m[k + 4] ** 2 + m[k + 8] ** 2) ** .5, 3) for k in range(3)], "at", [round(m[k], 2) for k in (3, 7, 11)])
        except Exception: traceback.print_exc()
        try: made, sounds, voice = makes.entrance(thing)
        except Exception: traceback.print_exc(); continue
        (out / f"{name}.json").write_text(json.dumps({"servers": game.servers} | made)); jobs.append((out / f"{name}.json", out / f"{name}-played", f"n{frames}"))
        k = collections.Counter("particles" if "system" in x else "mesh" for x in made["things"]); print("MADE", name, parts.tree(thing)["m_Name"], round(time.time() - a, 1), "s", (out / f"{name}.json").stat().st_size, "bytes", dict(k), "length", made["length"], "lands", made["lands"], "textures", len(made["textures"]), "sounds", sounds, "voice", voice, "card", json.dumps(made["card"])[:400])
    import token_like; tokens = token_like.Tokens(token_like.make(game, reader, parts)); looks = {}
    for name, c in cards.items():
        try: looks[name] = tokens.picture(c, 8, 8)
        except Exception: traceback.print_exc()
    print("ODD", makes.odd.most_common(40)); print("UNKNOWN", makes.unknown); entr_like.play(jobs); s = entr_like.Shower(wide=wide)
    for path, played, _ in jobs:
        try:
            shot(path.stem, entr_like.sheet(s.frames(path, str(played), token=looks.get(path.stem)), 6, path.stem), 82)
            if path.stem in apart: shot(path.stem + "_things", entr_like.one_by_one(s, path, str(played)), 82)
        except Exception: traceback.print_exc()
    print("ALL", round(time.time() - t), "s")
