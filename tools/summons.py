"""Scratch: what the entrances of minions are made of."""
import collections, json, time
from card_links import read_tables, number
from game_files import Game, check, unpack
from game_parts import Parts
from game_sounds import Reader
from unity_file import UnityFile
from plays import found_in

MODULES = ["ShapeModule", "EmissionModule", "SizeModule", "RotationModule", "ColorModule", "UVModule", "VelocityModule", "InheritVelocityModule", "LifetimeByEmitterSpeedModule", "ForceModule",
  "ExternalForcesModule", "ClampVelocityModule", "NoiseModule", "SizeBySpeedModule", "RotationBySpeedModule", "ColorBySpeedModule", "CollisionModule", "TriggerModule", "SubModule", "LightsModule", "TrailModule", "CustomDataModule"]

def survey(job):
    entry, stored, wanted, unity = job
    file = UnityFile(check(entry, unpack(stored)), unity); out = {}
    for n in wanted:
        roots = [p for p in file.together.get(n, []) if file.kind(p) == "GameObject"]
        if not roots: continue
        c = {k: collections.Counter() for k in ("kinds", "scripts", "modules", "shapes", "modes", "actions", "materials", "space", "scaling")}
        todo, things, depth = [(roots[-1], 0)], 0, 0
        while todo:
            place, d = todo.pop(); things += 1; depth = max(depth, d)
            fields = file.tree(place)
            for part in (x["component"]["m_PathID"] for x in fields["m_Component"]):
                kind = file.kind(part); c["kinds"][kind] += 1
                if kind in ("Transform", "RectTransform"):
                    todo += [(file.owner(ch["m_PathID"]), d + 1) for ch in file.tree(part)["m_Children"] if file.kind(ch["m_PathID"])]
                elif kind == "MonoBehaviour":
                    tree = file.tree(part); s = tree["m_Script"]
                    where = file.outside[s["m_FileID"] - 1] if s["m_FileID"] else "own"
                    c["scripts"][f"{where}|{s['m_PathID']}"] += 1
                    if isinstance(tree.get("fsm"), dict):
                        for state in tree["fsm"].get("states") or []:
                            for a in state["actionData"]["actionNames"]: c["actions"][a.split(".")[-1]] += 1
                elif kind == "ParticleSystem":
                    tree = file.tree(part)
                    for m in MODULES:
                        if tree.get(m, {}).get("enabled"): c["modules"][m] += 1
                    c["shapes"][tree["ShapeModule"]["type"] if tree["ShapeModule"]["enabled"] else "none"] += 1
                    c["space"][tree.get("moveWithTransform")] += 1; c["scaling"][tree.get("scalingMode")] += 1
                elif kind in ("ParticleSystemRenderer", "MeshRenderer", "SkinnedMeshRenderer", "TrailRenderer", "LineRenderer"):
                    tree = file.tree(part)
                    if kind == "ParticleSystemRenderer": c["modes"][tree["m_RenderMode"]] += 1
                    for m in tree["m_Materials"]:
                        if m["m_PathID"]: c["materials"][f"{file.outside[m['m_FileID'] - 1] if m['m_FileID'] else entry[0].rsplit('/', 1)[-1]}|{m['m_PathID']}"] += 1
        out[n] = {"name": file.tree(roots[-1])["m_Name"], "things": things, "depth": depth, **{k: dict(v) for k, v in c.items()}}
    return out

def main():
    t0 = time.time(); game = Game(); reader = Reader(game); parts = Parts(game, reader)
    tables = read_tables(reader.one("dbf.unity3d"))
    cards = {n: c for c, n in parts.cards.items() if c in tables.collectible}
    use = collections.defaultdict(list)
    for _, defs in reader.many("Card definitions", set(cards), parts.where, found_in):
        for n, d in defs.items():
            for ref in d["uses"].get("m_CustomSummonSpellPath", []): use[number(ref)].append(cards[n])
    print("PREFABS", len(use), "of", sum(map(len, use.values())), "cards;", len({parts.where.get(n) for n in use}), "files", round(time.time() - t0), "s", flush=True)
    found = {}
    for f, got in reader.many("Entrances", set(use), parts.where, survey): found |= got
    print("READ", len(found), round(time.time() - t0), "s", flush=True)
    total = {k: collections.Counter() for k in ("kinds", "scripts", "modules", "shapes", "modes", "actions", "space", "scaling")}; per = {k: collections.Counter() for k in total}
    for d in found.values():
        for k in total:
            total[k].update({str(a): b for a, b in d[k].items()}); per[k].update({str(a): 1 for a in d[k]})
    names = {}
    for key in total["scripts"]:
        where, place = key.split("|")
        try:
            inner = parts._inner.get(where.lower())
            if not inner:
                parts._open([n for n in reader.names if "script" in n.lower()]); inner = parts._inner.get(where.lower())
            names[key] = parts.tree((inner, int(place)))["m_ClassName"] if inner else key
        except Exception as e: names[key] = f"{key} {e}"
    for k in total:
        print("TOTAL", k, [(names.get(a, a), b, per[k][a]) for a, b in total[k].most_common(70)])
    json.dump({"use": use, "found": found}, open("/tmp/summons.json", "w"))
    sizes = sorted(found.items(), key=lambda x: -x[1]["things"])
    for n, d in sizes[:12] + sizes[len(sizes) // 2 - 6: len(sizes) // 2 + 6] + sizes[-12:]:
        print("ONE", d["name"], use[n], "things", d["things"], d["kinds"].get("ParticleSystem"), "particles", d["kinds"].get("MeshRenderer"), "meshes", d["kinds"].get("SkinnedMeshRenderer"), "skinned", d["kinds"].get("Animator"), "animators", len(d["materials"]), "materials")
