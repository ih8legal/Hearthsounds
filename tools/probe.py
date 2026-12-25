"""Scratch: cards with a mesh of their own for the picture, and the strengths of common effects."""
import json, os, subprocess, traceback, sys
import numpy as np
from PIL import Image
from dia import Dia, shot
from dia_draw import Painter as Models
from dia_all import every
from dia_line import Line
from card_links import number
from like import Like
if not os.path.exists("/tmp/cache/game-frames-d.json"): subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-d.json"], check=True)
D = Dia(); found = every(D); L = Like(path="/tmp/cache/game-frames-d.json"); M = Models(D, 768, L.gl); by = {c["id"]: c for c in L.hsj.values()}; ims = []
def mesh_of(ref):
    name, place = D.parts.numbered(number(ref)); f = D.parts.file(name); kind = f.kind(place)
    if kind == "Mesh": return D.mesh((name, place))
    ns = [n for n in D.walk(name, place) if n.get("mesh")]; print("   FBX", kind, [(n["name"], n["m"].round(3).tolist()) for n in ns]); return D.mesh(ns[0]["mesh"])
for card, d in sorted(found.items()):
    if card.startswith("HERO"): continue
    try:
        nodes = D.nodes(d["guid"]); line = Line(D, nodes)
        for c in line.changes:
            if c["key"] in ("_AlphaMul", "_ColorMul"): h = c["how"]["floatValue"]; print("CURVE", card, c["on"], c["piece"], c["key"], round(c["from"], 2), round(c["for"], 2), h["type"], round(h["value"], 3), [(round(k["time"], 3), round(k["value"], 3)) for k in h["curve"]["m_Curve"]][:12])
        own = [k for k in ("m_DiamondPlaneRTT_Hand", "m_DiamondBackground_Hand") if k in d]
        if not own and card not in ("EDR_493", "TIME_013", "TOY_607"): continue
        T = M.things(nodes); cc = [*d["m_DiamondPlaneRTT_CearColor"].values()]; print("OWN", card, by[card]["name"], [d[k] for k in own], [round(x, 2) for x in cc])
        for at in (.5, 7.4):
            pic = M.draw(T, at, clear=tuple(c * cc[3] for c in cc[:3]) + (cc[3],), line=line); a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = L.upload(pic[::-1].copy()); a["backdrop"] = (*cc[:3], 1.)
            for k, use in (("m_DiamondPlaneRTT_Hand", "plane"), ("m_DiamondBackground_Hand", "wall")):
                if k in d: m = mesh_of(d[k]); a[use] = L.own(m); print("   ", use, m["n"], m["pos"].min(0).round(3).tolist(), m["pos"].max(0).round(3).tolist(), m["uv"].min(0).round(3).tolist(), m["uv"].max(0).round(3).tolist())
            L.frame(a, "diamond"); L.texts(a, "diamond"); im = Image.new("RGBA", L.size, (246, 230, 196, 255)); im.alpha_composite(Image.fromarray(L.shot())); ims.append((card, im.convert("RGB")))
    except Exception: print("FAILED", card); traceback.print_exc()
for k in range(0, len(ims), 16):
    r = ims[k:k + 16]; print("SHEET", k // 16, [c for c, _ in r][::2]); r = [i.resize((250, 344), Image.LANCZOS) for _, i in r] + [Image.new("RGB", (250, 344))] * 16; shot(f"own{k // 16}", Image.fromarray(np.vstack([np.hstack([np.asarray(i) for i in r[j:j + 8]]) for j in (0, 8)])), 82)
