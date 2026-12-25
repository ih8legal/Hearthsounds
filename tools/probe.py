"""Scratch: animations that move the thing they are on."""
import json, traceback
from dia import Dia
from dia_all import every
import diamond_models as d
from model_motion import Animation, Clip, crc, PLACE, TURN, SIZE, DEGREES, TRANSFORM
D = Dia(); found = every(D); r3 = lambda x: x and [round(float(v), 3) for v in x]
for card in sorted(found):
    if card.startswith("HERO"): continue
    try:
        thing = D.parts.numbered(found[card]["guid"], "GameObject"); s = d.Scene(D.parts, thing)
        for i, free in s.free.items():
            if 0 in free.paths(): n = s.nodes[i]; print("FREE", card, n.name, "at", [r3(x) for x in n.at], "0:", [r3(free.at(0, TRANSFORM, k, free.begins)) for k in (PLACE, TURN, SIZE, DEGREES)], "mid:", [r3(free.at(0, TRANSFORM, k, (free.begins + free.ends) / 2)) for k in (PLACE, TURN, SIZE, DEGREES)], "root motion", free.ends)
            else: print("FREE BELOW", card, s.nodes[i].name, len(free.paths()), free.ends)
        for n in s.nodes:
            if not n.director: continue
            a = D.parts.follow(s.file, n.director["m_PlayableAsset"])
            if not a: continue
            bound = {D.parts.follow(s.file, b["key"]): s._by_place.get(b["value"]["m_PathID"]) for b in n.director["m_SceneBindings"]}
            def read(ref):
                x = D.parts.follow(a[0], ref); t = D.parts.tree(x) if x else None
                if not t or t.get("m_Muted"): return
                sc = D.parts.tree(D.parts.follow(x[0], t["m_Script"]))["m_ClassName"]; k = bound.get(x)
                if sc == "AnimationTrack" and k is not None:
                    q = s.nodes[k]; own = t.get("m_InfiniteClip") or t.get("m_AnimClip"); own = D.parts.follow(x[0], own) if own else None
                    print("TRACK", card, t["m_Name"], "->", q.name, "at", [r3(v) for v in q.at], {k2: (v if not isinstance(v, dict) else r3(v.values()) if set(v) <= set("xyzw") else "...") for k2, v in t.items() if "ffset" in k2 or k2 in ("m_Position", "m_EulerAngles", "m_ApplyAvatarMask")}, "own", bool(own))
                    for c in t.get("m_Clips", []):
                        p = D.parts.follow(x[0], c["m_Asset"]); f = D.parts.tree(p); an = D.parts.follow(p[0], f["m_Clip"]) if f.get("m_Clip") else None
                        if not an: continue
                        an = Animation(D.parts.tree(an)); print("   CLIP", round(c["m_Start"], 2), round(c["m_Duration"], 2), "in", c["m_ClipIn"], "speed", c["m_TimeScale"], "ex", c["m_PreExtrapolationMode"], c["m_PostExtrapolationMode"], "pos", r3(f["m_Position"].values()), r3(f["m_EulerAngles"].values()), "remove", f["m_RemoveStartOffset"], "paths", len(an.paths()), "ROOT" if 0 in an.paths() else "", *([[r3(an.at(0, TRANSFORM, k, z)) for k in (PLACE, TURN, SIZE, DEGREES)] for z in (0, an.ends / 2)] if 0 in an.paths() else []))
                for c in t.get("m_Children", []): read(c)
            for ref in D.parts.tree(a)["m_Tracks"]: read(ref)
    except Exception: print("FAILED", card); traceback.print_exc(limit=3)
