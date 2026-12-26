"""Scratch: what the scripts on the things of entrances have."""
import collections, contextlib, io, json, pickle
import shade_probe
from game_files import Game
from game_parts import Parts
from unity_file import Reader
def main():
    with contextlib.redirect_stdout(io.StringIO()): shade_probe.main()
    d = pickle.load(open("/tmp/shade.pickle", "rb")); g = Game(); r = Reader(g); parts = Parts(g, r); by = collections.defaultdict(list); cards = d["use"]
    for n, (name, title, _) in sorted(d["found"].items()):
        thing = parts.numbered(n, "GameObject"); f = parts.file(name); todo = [thing[1]]
        while todo:
            p = todo.pop()
            for c in f._components(p):
                k = f.kind(c)
                if k == "MonoBehaviour":
                    t = f.tree(c)
                    if "fsm" in t or "m_AudioClip" in t or "m_RandomClips" in t: continue
                    by[tuple(sorted(x for x in t if x not in ("m_GameObject", "m_Enabled", "m_Script", "m_Name")))].append((title, f.tree(p)["m_Name"], t, f))
                elif k in ("ParentConstraint", "PositionConstraint", "ScaleConstraint", "TrailRenderer", "LineRenderer", "SortingGroup"): by[k].append((title, f.tree(p)["m_Name"], f.tree(c), f))
            todo += f.children(p)
    def short(v, f):
        if isinstance(v, dict) and set(v) == {"m_FileID", "m_PathID"}: return ("@" + (f.tree(v["m_PathID"]).get("m_Name") or f.kind(v["m_PathID"])) if not v["m_FileID"] and v["m_PathID"] else None if not v["m_PathID"] else "other")
        if isinstance(v, dict): return {a: short(b, f) for a, b in v.items()}
        if isinstance(v, list): return [short(x, f) for x in v[:4]]
        return round(v, 3) if isinstance(v, float) else v
    for fields, rows in sorted(by.items(), key=lambda x: -len({r[0] for r in x[1]}))[:45]:
        t = {k: short(v, rows[0][3]) for k, v in rows[0][2].items() if k not in ("m_GameObject", "m_Script", "m_Name")}
        print("SCRIPT", len(rows), "in", len({r[0] for r in rows}), rows[0][0], "|", rows[0][1], json.dumps(t, default=str)[:1100])
        if "m_ObjectToRender" in fields:
            for key in fields:
                c = collections.Counter(json.dumps(short(r[2][key], r[3]), default=str)[:60] if not key.endswith("ToRender") and key not in ("m_RenderToObject",) else str(bool(r[2][key]["m_PathID"])) for r in rows); print("   R2T", key, c.most_common(6))
