"""Scratch: the places of the models' roots, and cards with a clear color that can't be seen through."""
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
    if kind != "GameObject": print("   ODD", ref, name, place, kind, {k: str(v)[:200] for k, v in list(f.tree(place).items())[:12]}); return None
    ns = [n for n in D.walk(name, place) if n.get("mesh")]; return D.mesh(ns[0]["mesh"])
for card, d in sorted(found.items()):
    try:
        nodes = D.nodes(d["guid"]); r = nodes[0]; t = r["trs"]; far = np.abs(t - np.eye(4)).max()
        if far > .01: print("ROOT", card, r["name"], t.round(3)[:3].tolist())
        for n in nodes[1:]:
            if n["depth"] == 1 and n.get("va"): print("  MODEL BELOW", card, n["name"], n["trs"].round(3)[:3].tolist())
    except Exception: print("FAILED", card); traceback.print_exc()
for card in "SW_448 EX1_298 SCH_351 FP1_030 TIME_013 LOE_011 TSC_908 BE_259 GDB_448 VAC_524 BAR_048 CATA_458".split():
    d = found[card]
    try:
        nodes = D.nodes(d["guid"]); line = Line(D, nodes); far = np.linalg.inv(nodes[0]["trs"])
        for n in nodes: n["m"] = far @ n["m"]
        T = M.things(nodes); cc = [*d["m_DiamondPlaneRTT_CearColor"].values()]
        for at in (.5, 7.4):
            pic = M.draw(T, at, line=line); a = L.about(by[card], L.white); a["has"].add("model"); a["model"] = L.upload(pic[::-1].copy()); a["backdrop"] = (*cc[:3], 1.)
            for k, use in (("m_DiamondPlaneRTT_Hand", "plane"), ("m_DiamondBackground_Hand", "wall")):
                m = mesh_of(d[k]) if k in d else None
                if m: a[use] = L.own(m); print("PLANE", card, use, json.dumps([[round(float(x), 3) for x in (*p, *u)] for p, u in zip(m["pos"], m["uv"])])) if at < 1 and card in ("EX1_298", "SCH_351") else None
            L.frame(a, "diamond"); L.texts(a, "diamond"); im = Image.new("RGBA", L.size, (246, 230, 196, 255)); im.alpha_composite(Image.fromarray(L.shot())); ims.append((card, im.convert("RGB")))
    except Exception: print("FAILED", card); traceback.print_exc()
for k in range(0, len(ims), 12):
    r = ims[k:k + 12]; print("SHEET", k // 12, [c for c, _ in r][::2]); r = [i.resize((330, 454), Image.LANCZOS) for _, i in r] + [Image.new("RGB", (330, 454))] * 12; shot(f"clear{k // 12}", Image.fromarray(np.vstack([np.hstack([np.asarray(i) for i in r[j:j + 6]]) for j in (0, 6)])), 82)
