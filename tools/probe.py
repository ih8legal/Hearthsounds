"""Scratch: how a minion falls on the board."""
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
from look import Look, r, tidy
game = Game(); reader = Reader(game); parts = Parts(game, reader); look = Look(parts)
def keys(c): return [[r(k["time"]), tidy(k["value"]), tidy(k["inSlope"]), tidy(k["outSlope"])] for k in c["m_Curve"]]
def clip(thing):
    t = parts.tree(thing); print("  CLIP", t["m_Name"], "legacy", t.get("m_Legacy"), "rate", t.get("m_SampleRate"), "wrap", t.get("m_WrapMode"))
    for kind in ("m_PositionCurves", "m_ScaleCurves", "m_EulerCurves", "m_RotationCurves", "m_FloatCurves"):
        for c in t.get(kind, []): print("    ", kind[2:], c.get("path"), c.get("attribute", ""), str(keys(c["curve"]))[:1500])
    if t.get("m_CompressedRotationCurves"): print("     compressed", len(t["m_CompressedRotationCurves"]))
    for e in t.get("m_Events", []): print("     EVENT", tidy(e))
WANT = ("Spawn", "Summon", "Drop", "Land")
for title, ref in (("PLAY", "23b7de16184fa8042bf6b734e7ca4d60"), ("MEDIUM", "b66403dbb17e349b7a74ccac69286f92"), ("LARGE", "513cb0dd369e94392a07ca635673e08d"), ("HAND", "d00eb0f79080e0749993fe4619e9143d")):
    name, root = parts.numbered(ref, "GameObject"); file = parts.file(name); print("=====", title)
    def go(place, path):
        f = file.tree(place); path += "/" + f["m_Name"]
        for c in f["m_Component"]:
            c = c["component"]["m_PathID"]
            if file.kind(c) == "Animation":
                t = file.tree(c); clips = [parts.follow(name, a) for a in t["m_Animations"]]; named = [(parts.tree(x)["m_Name"], x) for x in clips if x]
                print("ANIMATION", path, [n for n, _ in named])
                for n, x in named:
                    if title != "HAND" and any(w in n for w in WANT): clip(x)
        for ch in file.children(place): go(ch, path)
    go(root, "")
