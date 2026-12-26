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
    import re
    def rows(title, ref):
        thing = parts.numbered(ref, "GameObject"); out = {}
        for t in parts.file(thing[0]).parts(thing[1]):
            for k, v in t.items():
                if isinstance(v, list):
                    for row in v:
                        if isinstance(row, dict) and "m_Type" in row:
                            m = re.search(r"([\w ]+)\.prefab:([0-9a-f]{32})", str(row)); out[row["m_Type"]] = m and (m[1], m[2])
        print("ROWS", title, {k: v[0] if v else None for k, v in out.items() if k in (1, 2, 3, 4, 5, 6, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 80, 81, 82, 83, 84, 85) or (v and ("ummon" in v[0] or "Play" in v[0] and "In" in v[0]))}, flush=True)
        return out
    W = [m for m in re.findall(r"REF (Card_Play_Weapon\w*)\.prefab:([0-9a-f]{32})", open("/dev/null").read())]
    seen = set()
    loc = rows("LOCATION", "61e7cfa731bbf0f4da2199efe5d4b6a5"); hero = rows("HERO", "c7908ae61ab34412aa7f5a9bf3c89cf2")
    for k in (2, 24, 25): 
        if loc.get(k): deep("x.prefab:" + loc[k][1], f"LOCATION {k}", seen)
    if hero.get(2): deep("x.prefab:" + hero[2][1], "HERO 2", seen)
    tables(parts, 'WEAPON', '71f767d4f10681a45ac853936d1db800')
