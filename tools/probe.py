"""Scratch: which things of the game belong to playing a card."""
import re, json, collections
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
game = Game(); reader = Reader(game); parts = Parts(game, reader)
print("VERSION", game.version)
found = {}
for n in reader.names:
    if not (n.lower().endswith(".dll") and ("Assembly" in n or "Blizzard" in n or "Hearthstone" in n)): continue
    data = game.read(reader.names[n])
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){3,120}\.\x00(?:[a-z]\x00){2,8}:\x00(?:[0-9a-f]\x00){32}", data): found.setdefault(m.group().decode("utf-16-le"), n)
print("REFS", len(found))
for s in sorted(found):
    if re.search(r"(?i)summon|dust|slam|drop|land|impact|shake|spelltable|spell_table|card_play|play_|place|poof|puff|smoke", s): print("REF", s)
def script(file, tree):
    return tree.get("m_Script")
for s in sorted(found):
    if re.match(r"Card_Play_(Ally|Weapon|Hero|Location)\.prefab|Card_Hand_Ally\.prefab", s):
        thing = parts.numbered(s.split(":")[1], "GameObject"); print("PREFAB", s, thing and thing[0])
        if not thing: continue
        name, place = thing; file = parts.file(name)
        def walk(p, deep):
            tree = file.tree(p)
            for t in file.parts(p):
                def refs(x, path):
                    if isinstance(x, str) and re.search(r"\.\w+:[0-9a-f]{32}", x): print("   " * deep, tree["m_Name"], path, x)
                    elif isinstance(x, dict): [refs(v, f"{path}.{k}") for k, v in x.items()]
                    elif isinstance(x, list): [refs(v, f"{path}[{i}]") for i, v in enumerate(x[:400])]
                refs(t, "")
            if deep < 2:
                for c in file.children(p): walk(c, deep + 1)
        try: walk(place, 0)
        except Exception as e: print("ODD", repr(e)[:300])
