"""Scratch: how locations, weapons and spells are played."""
import re, sys, traceback
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
from card_links import number
from look_in import Looker
def tables(parts, title, ref):
    thing = parts.numbered(ref, "GameObject"); name, place = thing; file = parts.file(name)
    for t in file.parts(place):
        for path, v in list(t.items()):
            if "SpellTable" in path or "spellTable" in path: print("TABLE of", title, path, v)
        text = str({k: v for k, v in t.items()})
        for m in sorted(set(re.findall(r"([\w ]*SpellTable[\w ]*)\.prefab:([0-9a-f]{32})", text))): print("USES", title, m)
if __name__ == '__main__':
    game = Game(); reader = Reader(game); parts = Parts(game, reader); look = Looker(parts)
    for title, ref in (("LOCATION", "f4ee385d6c5c2a54cb83c817676b3e96"), ("HERO", "42cbbd2c4969afb46b3887bb628de19d")): tables(parts, title, ref)
    def deep(ref_or_thing, title, seen):
        """A prefab, and the ones that it makes others from."""
        thing = parts.numbered(number(ref_or_thing), "GameObject") if isinstance(ref_or_thing, str) else ref_or_thing
        if not thing or thing in seen: return
        seen.add(thing); print("=== ", title, thing[0], flush=True)
        try: look.show(thing)
        except Exception: traceback.print_exc(file=sys.stdout)
        file = parts.file(thing[0])
        for t in file.parts(thing[1]):
            for k, v in t.items():
                if isinstance(v, dict) and isinstance(v.get("m_Prefab"), dict) and v["m_Prefab"]["m_PathID"] and v.get("m_Enabled", 1):
                    on = parts.follow(thing[0], v["m_Prefab"])
                    if on:
                        f2 = parts.file(on[0]); own = f2.owner(on[1]) if f2.kind(on[1]) != "GameObject" else on[1]
                        print("USES", title, k, {a: b for a, b in v.items() if isinstance(b, (int, float)) and b}); deep((on[0], own), f"{title} > {k}", seen)
    seen = set()
    deep("x.prefab:563aacc1b2a435441988eae90cf8de94", "Fireball", seen)
    from plays import found_in
    from card_links import read_tables
    want = {"CORE_EX1_298": "Ragnaros", "CORE_EX1_543": "KingKrush", "CORE_ICC_314": "LichKing", "RLK_116": "newer"}
    defs = {parts.cards[c]: c for c in want if c in parts.cards}
    for _, got in reader.many("Card definitions", set(defs), parts.where, found_in):
        for n, d in got.items():
            for ref in d["uses"].get("m_CustomSummonSpellPath", []): deep(ref, want[defs[n]], seen)
