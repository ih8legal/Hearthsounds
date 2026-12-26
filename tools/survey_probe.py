"""Scratch: what all entrances are made of."""
import collections, concurrent.futures, json, multiprocessing, os, struct, sys, time, traceback
import entrances as E
from card_links import number, read_tables
from entrance_show import Stage
from game_files import Game
from game_parts import Lists, Parts
from model_paints import is_known
from playmaker import read_machine
from unity_file import Reader
from diamond_models import Materials, Models
P = None; KNOWN = {}
def short(v, d=0):
    if isinstance(v, dict): return {k: short(x, d + 1) for k, x in v.items() if k not in ("m_GameObject", "m_Script", "m_Name", "m_EditorClassIdentifier", "m_EditorHideFlags")}
    if isinstance(v, list): return [short(x, d + 1) for x in v[:6]] + (["..", len(v)] if len(v) > 6 else [])
    return round(v, 4) if isinstance(v, float) else v
def walk(file, place, out, path=""):
    t = file.tree(place); kids = []; out.append((path, place, t))
    for c in (c["component"]["m_PathID"] for c in t["m_Component"]):
        if file.kind(c) in ("Transform", "RectTransform"): kids = [file.owner(k["m_PathID"]) for k in file.tree(c)["m_Children"]]
    for k in kids: walk(file, k, out, f"{path}/{file.tree(k)['m_Name']}")
SCRIPT = {}
def script(name, ref):
    s = P.follow(name, ref)
    if s not in SCRIPT: SCRIPT[s] = P.tree(s)["m_ClassName"] if s else None
    return SCRIPT[s]
def survey(job):
    n, card = job; o = {"scripts": collections.Counter(), "actions": collections.Counter(), "skins": [], "shapes": collections.Counter(), "trails": collections.Counter(), "paints": collections.Counter(), "rtt": [], "lit": collections.Counter(), "names": [], "ambient": [], "kinds": collections.Counter()}
    try:
        thing = P.numbered(n, "GameObject")
        if not thing: return card, None
        name, root = thing; file = P.file(name); nodes = []; walk(file, root, nodes); mats = Materials(P); by = {c["component"]["m_PathID"]: path for path, _, t in nodes for c in t["m_Component"]}
        for path, place, t in nodes:
            for c in (c["component"]["m_PathID"] for c in t["m_Component"]):
                k = file.kind(c); o["kinds"][k] += 1
                if k == "MonoBehaviour":
                    f = file.tree(c); s = script(name, f["m_Script"]); o["scripts"][s] += 1
                    if s == "RenderToTexture": o["rtt"].append((path, short(f), {x: by.get(f[x]["m_PathID"]) for x in f if isinstance(f[x], dict) and f[x].get("m_PathID") and not f[x].get("m_FileID")}))
                    if "mbient" in json.dumps(short(f)): o["ambient"].append((path, s, {k: short(v) for k, v in f.items() if "mbient" in k}))
                    if "fsm" in f:
                        for st in f["fsm"]["states"]:
                            for a in st["actionData"]["actionNames"]: o["actions"][a.split(".")[-1]] += 1
                elif k == "SkinnedMeshRenderer":
                    f = file.tree(c); m = P.follow(name, f["m_Mesh"]); mt = P.tree(m) if m else None
                    if mt:
                        ch = mt["m_VertexData"]["m_Channels"]; use = [(i, x["stream"], x["offset"], x["format"], x["dimension"]) for i, x in enumerate(ch) if x["dimension"]]
                        o["skins"].append((path, len(f["m_Bones"]), len(mt["m_BindPose"]), mt["m_VertexData"]["m_VertexCount"], mt["m_MeshCompression"], [u for u in use if u[0] in (1, 12, 13)], len(mt.get("m_VariableBoneCountWeights", {}).get("m_Data", [])), sum(1 for w in f.get("m_BlendShapeWeights", []) if w), f["m_Enabled"]))
                    for x in f["m_Materials"]:
                        q = P.follow(name, x); q = q and mats[q]
                        if q: o["paints"][q["shader"]] += 1
                elif k == "ParticleSystem":
                    f = file.tree(c); h = f["ShapeModule"]
                    if h["enabled"]: o["shapes"][(h["type"], h.get("placementMode"), h["m_Mesh"]["m_PathID"] != 0, h["m_MeshRenderer"]["m_PathID"] != 0, h["m_SkinnedMeshRenderer"]["m_PathID"] != 0, h.get("m_UseMeshColors"), h.get("m_UseMeshMaterialIndex"))] += 1
                    if f["TrailModule"]["enabled"]: q = f["TrailModule"]; o["trails"][(q["mode"], q["textureMode"], q["worldSpace"], q["dieWithParticles"], q["sizeAffectsWidth"], q.get("ribbonCount"), q.get("splitSubEmitterRibbons"), q.get("attachRibbonsToTransform"))] += 1
                elif k in ("MeshRenderer", "ParticleSystemRenderer", "TrailRenderer", "LineRenderer"):
                    f = file.tree(c)
                    for x in f["m_Materials"]:
                        q = P.follow(name, x); q = q and mats[q]
                        if q:
                            o["paints"][q["shader"]] += 1; v = q["numbers"].get("_LightingBlend") if "numbers" in q else None
                            if v is not None: o["lit"][v] += 1
        o["names"] = [p for p, _, _ in nodes]; o["bundle"] = name
    except Exception as e: return card, traceback.format_exc()[-600:]
    return card, o
def main():
    global P
    t0 = time.time(); game = Game(); reader = Reader(game); parts = P = Parts(game, reader); collectible = read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: card for card, n in parts.cards.items() if card in collectible}; wanted = {}
    for _, found in reader.many("Card definitions", set(cards), parts.where, E.summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(cards[n])
    jobs = sorted(((x, c[0]) for x, c in wanted.items()), key=lambda j: parts.where.get(j[0]) or ""); print("JOBS", len(jobs), round(time.time() - t0), "s", flush=True)
    m = next(iter(parts.cards)); 
    with multiprocessing.get_context("fork").Pool(8) as pool: found = pool.map(survey, jobs, chunksize=30)
    print("SURVEYED", round(time.time() - t0), "s"); bad = [(c, x) for c, x in found if isinstance(x, str)]; print("BAD", len(bad), bad[:3]); print("GONE", [c for c, x in found if x is None]); good = [(c, x) for c, x in found if isinstance(x, dict)]
    for what in ("kinds", "scripts", "actions", "shapes", "trails", "paints", "lit"):
        many, where = collections.Counter(), collections.defaultdict(list)
        for c, x in good:
            for k, v in x[what].items(): many[k] += v; where[k].append(c)
        print("==", what)
        for k, v in sorted(many.items(), key=lambda z: -len(where[z[0]])):
            mark = ("" if is_known(k) else "UNKNOWN ") if what == "paints" else ("" if what != "actions" or hasattr(Stage, f"do_{k}") else "- ")
            if what == "paints" and not mark and len(where[k]) > 3: continue
            print("  ", mark, k, v, "in", len(where[k]), where[k][:5])
    print("== skins"); ch = collections.Counter(); bones = collections.Counter()
    for c, x in good:
        for s in x["skins"]: ch[str(s[5]) + f" compressed {s[4]} variable {bool(s[6])} shapes {bool(s[7])}"] += 1; bones[min(s[1] // 8 * 8, 200)] += 1
    print(ch.most_common(30)); print("bones", sorted(bones.items())); print([(c, s) for c, x in good for s in x["skins"] if s[1] > 60][:12])
    print("== rtt")
    for c, x in good:
        for r in x["rtt"]: print(c, json.dumps(r)[:1500])
    print("== ambient")
    for c, x in good:
        for r in x["ambient"][:2]: print(c, r)
    for n in ("ORG.prefab:f1880bb09582d6a429a79214401dfb5c", "STW.prefab", "CATA.prefab:e6c29e94d79a55344976d99587f78fbd", "TTN.prefab:561434872abcf8e4cb94a43b01e99f87", "NAX.prefab:75a741c7a6b9a2c48b505a808bf0f528", "WW.prefab:f62bd7d93bfd983469707100fc48a6e8"):
        t = parts.numbered(number(n), "GameObject") if ":" in n else None
        if t:
            nodes = []; walk(parts.file(t[0]), t[1], nodes)
            for path, place, tt in nodes:
                for c in (c["component"]["m_PathID"] for c in tt["m_Component"]):
                    if parts.file(t[0]).kind(c) == "MonoBehaviour":
                        f = parts.file(t[0]).tree(c)
                        if any("mbient" in k for k in f): print("BOARD", n[:4], path, {k: short(v) for k, v in f.items() if "mbient" in k or "ight" in k})
    print("DONE", round(time.time() - t0), "s")
