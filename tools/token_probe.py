"""Scratch: what a minion on the board is made of."""
import json, time, traceback
import game_frames as G
from card_frames import NOWHERE, frame, everything, walk, purposes, actor_of, PAINTS
from game_files import Game
from game_parts import Parts
from unity_file import Reader
from dia import shot
def main():
    t0 = time.time(); game = Game(); reader = Reader(game); parts = Parts(game, reader); names = {parts.where.get(n) for v in G.PREFABS.values() for n in v.values()}; print("BUNDLES", names); found = {}
    for b in sorted(filter(None, names)):
        f = parts.file(b)
        for n, places in f.together.items():
            for p in places:
                if f.kind(p) == "GameObject":
                    name = f.tree(p)["m_Name"]
                    if "Play" in name or "Hero" in name[:12]: print("PREFAB", b, n, name); found.setdefault(name, n)
    for name in ("Card_Play_Ally", "Card_Play_Ally_Premium", "Card_Play_Hero"):
        if name not in found: print("NO", name); continue
        g = G.Gatherer(parts); tree = g.tree(parts.numbered(found[name], "GameObject"), NOWHERE); print("==", name, [n for n, _ in tree["scripts"]], "below", [n["name"] for n in tree["below"]])
        a = actor_of(tree); print("ACTOR", {k: v for k, v in a.items() if isinstance(v, dict) and v.get("m_PathID") or k.endswith("Idx")})
        cond, uses = purposes(tree)
        for node, at, only, drawn in walk(tree, cond):
            if node["mesh"]: print("  ", node["name"], "drawn", drawn, "only", only, "at", [round(x, 3) for x in at], "mesh", parts.tree(node["mesh"])["m_Name"] if node["mesh"] != "quad" else "quad", [(g.materials[m]["shader"], {k: (parts.tree(t[0])["m_Name"] if t[0] else None, t[1], t[2]) for k, t in g.materials[m]["textures"].items()}, {k: v for k, v in g.materials[m]["colors"].items() if k in ("_Color", "_SecondTint")}) for m in node["materials"] if m in g.materials])
        for node in everything(tree):
            for n, f in node["scripts"]:
                if n not in ("Actor", "UberText", "HighlightSilhouetteInclude", "Bone"): print("   SCRIPT", node["name"], n, json.dumps({k: v for k, v in f.items() if not k.startswith("m_Game")}, default=str)[:300])
    print("TOKEN DONE", round(time.time() - t0))
