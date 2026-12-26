"""Scratch: what some paint programs call their properties."""
import json, sys
from game_files import Game
from game_parts import Parts
from unity_file import Reader
from entrance_show import Show
import stays_probe
def main(cards, shaders):
    from card_links import read_tables
    from entrances import summons_in
    game = Game(); reader = Reader(game); P = Parts(game, reader); by = {n: c for c, n in P.cards.items() if c in cards}; done = set()
    for _, found in reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items():
            thing = P.numbered(x, "GameObject")
            if not thing: continue
            s = Show(P, thing)
            for node in s.nodes:
                for key in node.materials or []:
                    if not key: continue
                    tree = P.tree(key); prog = P.follow(key[0], tree["m_Shader"])
                    if not prog or prog in done: continue
                    form = P.tree(prog)["m_ParsedForm"]
                    if form["m_Name"] not in shaders: continue
                    done.add(prog); print("SHADER", form["m_Name"], "KEYWORDS", form.get("m_KeywordNames"))
                    for p in form["m_PropInfo"]["m_Props"]: print("  PROP", p["m_Name"], "|", p["m_Description"], "|", p["m_Attributes"], "|", p["m_Type"], [round(p[f"m_DefValue[{i}]"], 3) for i in range(4)], p["m_DefTexture"]["m_DefaultName"])
                if node.materials and "_VertexMaskUVScaleOffset" in str(node.materials): pass
            for i, node in enumerate(s.nodes):
                for key in node.materials or []:
                    if not key: continue
                    tree = P.tree(key); sp = tree["m_SavedProperties"]; f = dict(sp["m_Floats"]); c = {k: [round(x, 3) for x in v.values()] for k, v in sp["m_Colors"]}
                    if "_VertexMaskUVScaleOffset" in c and (f.get("_VertexMask") or any("VERTEXMASK" in k for k in tree.get("m_ValidKeywords") or [])):
                        print("MASKED", by[n], node.path[-50:], tree["m_Name"], "MASK", f.get("_VertexMask"), {k: round(v, 3) for k, v in f.items() if "Vertex" in k or "Fadeout" in k or "Dissolve" in k}, {k: v for k, v in c.items() if "Vertex" in k}, tree.get("m_ValidKeywords"), "colors", bool(node.mesh) and not isinstance(node.mesh, int) and len([1 for ch in P.tree(node.mesh)["m_VertexData"]["m_Channels"] if ch["dimension"] & 15]), "CH3", bool(node.mesh) and not isinstance(node.mesh, int) and P.tree(node.mesh)["m_VertexData"]["m_Channels"][3]["dimension"])
