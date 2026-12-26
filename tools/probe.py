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
    from plays import found_in
    from card_links import read_tables
    want = {"CS2_029": "Fireball", "CS2_024": "Frostbolt", "EX1_279": "Pyroblast", "CS2_022": "Polymorph", "CS2_032": "Flamestrike", "CORE_CS2_093": "Consecration", "BT_429": "Metamorphosis", "CORE_EX1_312": "Twisting Nether"}
    defs = {parts.cards[c]: c for c in want if c in parts.cards}
    for _, got in reader.many("Card definitions", set(defs), parts.where, found_in):
        for n, d in got.items():
            print("CARD", defs[n], want[defs[n]], {k: v for k, v in d["uses"].items() if "Emote" not in k})
            for ref in d["uses"].get("m_PlayEffectDef.m_SpellPath", []) + d["uses"].get("m_PlayEffectDef.m_SoundSpellPaths[]", []):
                thing = parts.numbered(number(ref), "GameObject")
                if thing:
                    print("=== ", defs[n], ref, thing[0])
                    try: look.show(thing)
                    except Exception: traceback.print_exc(file=sys.stdout)
