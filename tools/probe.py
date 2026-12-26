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
        for p in places:
            form = f.tree(p)["m_ParsedForm"]
            if not re.search(r"R2T|RTT|RenderTo|RenderTex|Diamond|AlphaFill", form["m_Name"]): continue
            for n, sub in enumerate(form["m_SubShaders"][:1]):
                for k, pas in enumerate(sub["m_Passes"]):
                    st = pas["m_State"]; b = st["rtBlend0"]
                    print("SHADER", form["m_Name"], "pass", k, st.get("m_Name"), "blend", [(b[x]["val"], b[x]["name"]) for x in ("srcBlend", "destBlend", "srcBlendAlpha", "destBlendAlpha")], "mask", b["colMask"]["val"], "zwrite", st["zWrite"]["val"], "ztest", st["zTest"]["val"], "props", [q["m_Name"] for q in form["m_PropInfo"]["m_Props"]][:12])
