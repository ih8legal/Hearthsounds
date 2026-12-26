"""Scratch: with what the game lays the scene's picture on a diamond card."""
import json
from game_files import Game
from game_parts import Parts
from game_sounds import Reader
from game_frames import PREFABS
from diamond_models import Materials, setting

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader); materials = Materials(parts)
    guid = PREFABS["MINION"]["diamond"]
    thing = parts.numbered(guid, "GameObject"); file = parts.file(thing[0])
    print("PREFAB", guid, file.tree(thing[1])["m_Name"])
    by, todo, order = {}, [(thing[1], "", True)], []
    while todo:
        at, path, on = todo.pop(0); tree = file.tree(at); name = f"{path}/{tree['m_Name']}"; on = on and bool(tree["m_IsActive"]); order.append((at, name, on))
        for c in tree["m_Component"]:
            p = c["component"]["m_PathID"]; by[p] = name
            if file.kind(p) == "Transform": todo += [(file.owner(b["m_PathID"]), name, on) for b in file.tree(p)["m_Children"]]
        by[at] = name
    def plain(v, deep=0):
        if isinstance(v, dict) and "m_PathID" in v: return by.get(v["m_PathID"], f"->{v['m_FileID']}:{v['m_PathID']}" if v["m_PathID"] else None)
        if isinstance(v, dict): return {k: plain(x) for k, x in v.items()}
        if isinstance(v, list): return [plain(x) for x in v[:12]]
        return round(v, 4) if isinstance(v, float) else v
    for at, name, on in order:
        tree = file.tree(at)
        for c in tree["m_Component"]:
            p = c["component"]["m_PathID"]; kind = file.kind(p)
            if kind == "MonoBehaviour":
                f = file.tree(p); s = parts.follow(thing[0], f["m_Script"]); cls = parts.tree(s)["m_ClassName"] if s else None
                if cls and ("Diamond" in cls or "RenderToTexture" in cls or "RTT" in cls): print("SCRIPT", name, cls, json.dumps({k: plain(v) for k, v in f.items() if k not in ("m_Script", "m_GameObject", "m_Name")}, default=str)[:3000])
                rtt = {k: plain(v) for k, v in f.items() if "RTT" in k or "iamond" in k}
                if rtt: print("FIELDS", name, cls, json.dumps(rtt, default=str)[:1500])
            if kind in ("MeshRenderer", "SkinnedMeshRenderer") and ("RTT" in name or "iamond" in name.split("/")[-1] or "ortrait" in name.split("/")[-1]):
                f = file.tree(p)
                for m in f["m_Materials"]:
                    q = parts.follow(thing[0], m)
                    if not q: print("RENDERER", name, on, f["m_Enabled"], None); continue
                    x = materials[q]
                    print("RENDERER", name, on, f["m_Enabled"], "order", f["m_SortingOrder"], parts.tree(q)["m_Name"], x["shader"], "queue", x["queue"], "blend", [setting(x, s) for s in x["blend"]], "cull", setting(x, x["cull"]), "keywords", sorted(x["keywords"]), "floats", {k: round(v, 3) for k, v in x["floats"].items()}, "colors", {k: [round(n, 3) for n in v] for k, v in x["colors"].items()}, "textures", sorted(x["textures"]))
