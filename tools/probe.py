"""Scratch: timelines and animators of diamond models."""
import json, traceback, collections
import numpy as np
from dia import Dia
from dia_all import every
from dia_time import curves, what, crc
D = Dia(); found = every(D); tracks, props, wraps, owners = (collections.Counter() for _ in range(4)); shown = 0
def paths(nodes): root = nodes[0]["path"]; return {crc(n["path"][len(root) + 1:]): n for n in nodes}
def sub(nodes, n): k = nodes.index(n); out = [n]; [out.append(x) if x["depth"] > n["depth"] else None for x in nodes[k + 1:] if (not out or True) and all(y["depth"] > n["depth"] for y in nodes[k + 1: nodes.index(x) + 1])]; return out
def clip_lines(clip, nodes, n):
    base = n["path"]; by = {crc(x["path"][len(base) + 1:] if x is not n else ""): x for x in sub(nodes, n)}; rows = []
    for path, typ, attr, custom, part, v in curves(clip):
        x = by.get(path); kind = "?" if x is None else "particles" if x.get("ParticleSystemRenderer") else "mesh" if x.get("mesh") else "empty"; w = what(typ, attr, custom); changes = v[0] != "same" and len({round(k[1][3], 3) for k in v[1]} if v[0] == "keys" else {round(q, 3) for q in v[3]}) > 1
        rows.append((x["name"] if x else path, kind, typ, w, part, changes, v)); props[(kind, typ, w, changes)] += 1
    return rows
for card in sorted(found):
    if card.startswith("HERO"): continue
    try:
        nodes = D.nodes(found[card]["guid"]); show = card in ("CATA_470", "DEEP_020", "BE_259", "TIME_609", "VAC_415", "RLK_803")
        for n in nodes:
            d = n.get("PlayableDirector")
            if d and n["on"]:
                name = n["file"]; wraps[(d["m_InitialState"], d["m_WrapMode"], d["m_Enabled"])] += 1; a = D.parts.follow(name, d["m_PlayableAsset"])
                if not a: print("NOASSET", card); continue
                t = D.parts.tree(a); bind = {D.parts.follow(name, b["key"]): b["value"] for b in d["m_SceneBindings"]}
                if show: print("DIRECTOR", card, t["m_Name"], {k: d[k] for k in ("m_InitialState", "m_WrapMode", "m_InitialTime", "m_DirectorUpdateMode")}, {k: v for k, v in t.items() if k in ("m_DurationMode", "m_FixedDuration", "m_EditorSettings")})
                def track(ref, depth=0):
                    x = D.parts.follow(a[0], ref)
                    if not x: return
                    tr = D.parts.tree(x); sc = D.parts.follow(x[0], tr["m_Script"]); kind = D.parts.tree(sc)["m_ClassName"] if sc else "?"; tracks[(kind, bool(tr.get("m_Muted")))] += 1; b = bind.get(x); o = None
                    if b and b["m_PathID"]:
                        f = D.parts.file(name); o = f.owner(b["m_PathID"]) if f.kind(b["m_PathID"]) != "GameObject" else b["m_PathID"]; o = f.tree(o)["m_Name"] if o else None
                    if show: print("  " * depth + " TRACK", kind, tr["m_Name"], "->", o, "muted", tr.get("m_Muted"))
                    for c in tr.get("m_Clips", []):
                        q = D.parts.follow(x[0], c["m_Asset"]); qt = D.parts.tree(q) if q else {}; extra = {k: v for k, v in qt.items() if k not in ("m_GameObject", "m_Script", "m_Name", "m_Enabled")}
                        if show: print("  " * depth + "   CLIP", c["m_DisplayName"], round(c["m_Start"], 3), round(c["m_Duration"], 3), "scale", c["m_TimeScale"], json.dumps(extra)[:300])
                        ac = D.parts.follow(q[0], qt["m_Clip"]) if qt.get("m_Clip") else None
                        if ac and o:
                            node = next(z for z in nodes if z["name"] == o); rows = clip_lines(D.parts.tree(ac), nodes, node)
                            if show: [print("  " * depth + "      CURVE", r[:6], json.dumps(r[6])[:260]) for r in rows if r[5]][:12]
                    if tr.get("m_AnimClip") and D.parts.follow(x[0], tr["m_AnimClip"]) and o:
                        node = next(z for z in nodes if z["name"] == o); rows = clip_lines(D.parts.tree(D.parts.follow(x[0], tr["m_AnimClip"])), nodes, node)
                        if show: print("  " * depth + "   OWNCLIP"); [print("  " * depth + "      CURVE", r[:6], json.dumps(r[6])[:260]) for r in rows if r[5]][:12]
                    for r in tr.get("m_Children", []): track(r, depth + 1)
                for r in t["m_Tracks"]: track(r)
            if n.get("Animator") and n["on"]:
                c = D.parts.follow(n["file"], n["Animator"]["m_Controller"]); 
                if not c: owners["animator without a controller"] += 1; continue
                ct = D.parts.tree(c); owners["animator with"] += 1
                for r in ct["m_AnimationClips"]:
                    ac = D.parts.follow(c[0], r); at = D.parts.tree(ac); rows = clip_lines(at, nodes, n); m = at["m_MuscleClip"]
                    if show: print("ANIMATOR", card, n["name"], at["m_Name"], "from", m["m_StartTime"], "to", m["m_StopTime"], "loop", m["m_LoopTime"]); [print("      CURVE", r[:6], json.dumps(r[6])[:200]) for r in [x for x in rows if x[5]][:10]]
    except Exception: print("FAILED", card); traceback.print_exc()
print("WRAPS", wraps); print("TRACKS", tracks.most_common(20)); print("OWNERS", owners)
for (kind, typ, w, ch), c in props.most_common(90): print("PROP", c, kind, typ, w, "changes" if ch else "same")
