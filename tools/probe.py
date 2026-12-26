"""Scratch: how the game's own materials for rendered pictures blend."""
import re
from game_files import Game
from game_parts import Parts
from game_sounds import Reader
from game_frames import PREFABS

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    thing = parts.numbered(PREFABS["MINION"]["diamond"], "GameObject"); file = parts.file(thing[0])
    files, todo = set(), [thing[1]]
    while todo:
        tree = file.tree(todo.pop(0))
        for c in tree["m_Component"]:
            p = c["component"]["m_PathID"]
            if file.kind(p) == "Transform": todo += [file.owner(b["m_PathID"]) for b in file.tree(p)["m_Children"]]
            if file.kind(p) == "MeshRenderer":
                for m in file.tree(p)["m_Materials"]:
                    q = parts.follow(thing[0], m)
                    s = q and parts.follow(q[0], parts.tree(q)["m_Shader"])
                    if s: files.add(s[0])
    names = [n for n in parts._names if "shader" in n.lower()]
    print("FILES", names)
    for name in names:
        try: f = parts.file(name)
        except Exception as e: print("NOT", name, repr(e)); continue
        places = f.places("Shader")
        print("OBJECTS", name, len(places))
        rows = []
        for p in places:
            form = f.tree(p)["m_ParsedForm"]
            b = form["m_SubShaders"][0]["m_Passes"][0]["m_State"]["rtBlend0"] if form["m_SubShaders"] and form["m_SubShaders"][0]["m_Passes"] else None
            rows.append(form["m_Name"] + ":" + (",".join(str(int(b[x]["val"])) for x in ("srcBlend", "destBlend", "srcBlendAlpha", "destBlendAlpha")) if b else "-"))
        for i in range(0, len(rows), 8): print("NAMES", " | ".join(sorted(rows)[i:i + 8]))
