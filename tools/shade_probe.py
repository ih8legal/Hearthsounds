"""Scratch: which shaders the entrances of minions use."""
import collections, json, pickle, time
from card_links import read_tables, number
from game_files import Game, check, unpack
from game_parts import Parts
from plays import found_in
from unity_file import Reader, UnityFile

def ref(file, r): return ((file.outside[r["m_FileID"] - 1].lower() if r["m_FileID"] else ""), r["m_PathID"]) if r and r["m_PathID"] else None
def prefabs(job):
    entry, stored, wanted, unity = job; file = UnityFile(check(entry, unpack(stored)), unity); name = entry[0].rsplit("/", 1)[-1]; out = {}
    for n in wanted:
        roots = [p for p in file.together.get(n, []) if file.kind(p) == "GameObject"]
        if not roots: continue
        got, todo = [], [(roots[-1], True)]
        while todo:
            place, on = todo.pop(); f = file.tree(place); on = on and f["m_IsActive"]
            for c in (x["component"]["m_PathID"] for x in f["m_Component"]):
                k = file.kind(c)
                if k in ("Transform", "RectTransform"): todo += [(file.owner(ch["m_PathID"]), on) for ch in file.tree(c)["m_Children"] if file.kind(ch["m_PathID"])]
                elif k in ("ParticleSystemRenderer", "MeshRenderer", "SkinnedMeshRenderer", "TrailRenderer", "LineRenderer"):
                    t = file.tree(c)
                    if t["m_Enabled"] and t.get("m_RenderMode") != 5: got += [(k, t.get("m_RenderMode"), ref(file, m)) for m in t["m_Materials"][:1 if k == "ParticleSystemRenderer" else 9]]
        out[n] = (name, file.tree(roots[-1])["m_Name"], got)
    return out
def materials(job):
    entry, stored, wanted, unity = job; file = UnityFile(check(entry, unpack(stored)), unity); out = {}
    for key in wanted:
        if file.kind(key[1]) != "Material": continue
        t = file.tree(key[1]); s = t["m_SavedProperties"]
        out[key] = {"name": t["m_Name"], "shader": ref(file, t["m_Shader"]), "words": t.get("m_ValidKeywords") or [], "queue": t["m_CustomRenderQueue"], "tex": sorted(k for k, v in s["m_TexEnvs"] if v["m_Texture"]["m_PathID"]), "floats": dict(s["m_Floats"])}
    return out
def shaders(job):
    entry, stored, wanted, unity = job; file = UnityFile(check(entry, unpack(stored)), unity); out = {}
    for key in wanted:
        t = file.tree(key[1]); p = t["m_ParsedForm"]; out[key] = p["m_Name"]
    return out
def level(reader, parts, what, keys, job):
    where = {k: k[0] for k in keys}; out = {}
    for _, got in reader.many(what, keys, where, job): out |= got
    return out
def main():
    t0 = time.time(); game = Game(); reader = Reader(game); parts = Parts(game, reader); tables = read_tables(reader.one("dbf.unity3d"))
    cards = {n: c for c, n in parts.cards.items() if c in tables.collectible}; use = collections.defaultdict(list)
    for _, defs in reader.many("Card definitions", set(cards), parts.where, found_in):
        for n, d in defs.items():
            for r in d["uses"].get("m_CustomSummonSpellPath", []): use[number(r)].append(cards[n])
    found = {}
    for _, got in reader.many("Entrances", set(use), parts.where, prefabs): found |= got
    def key(name, r): return ((parts.beside(name, r[0]) if r[0] else name), r[1])
    drawn = {n: [(k, mode, key(name, r)) for k, mode, r in got if r] for n, (name, _, got) in found.items()}
    wanted = {m for d in drawn.values() for _, _, m in d if m[0]}; mats = level(reader, parts, "Materials", wanted, materials); print("MATS", len(wanted), len(mats), round(time.time() - t0), "s", flush=True)
    sh = {k: key(k[0], m["shader"]) for k, m in mats.items() if m["shader"]}; names = level(reader, parts, "Shaders", {s for s in sh.values() if s[0]}, shaders); print("SHADERS", len(names), round(time.time() - t0), "s", flush=True)
    total, per, byn = collections.Counter(), collections.Counter(), collections.defaultdict(set)
    for n, d in drawn.items():
        for k, mode, m in d: s = names.get(sh.get(m), "?"); total[s] += 1; byn[n].add(s)
    for s in byn.values(): per.update(s)
    print("USE", [(s, c, per[s]) for s, c in total.most_common(90)])
    known, order = set(), []
    left = dict(byn)
    for _ in range(60):
        done = sum(1 for s in byn.values() if s <= known); gain = collections.Counter()
        for s in byn.values():
            miss = s - known
            for x in miss: gain[x] += 1 / len(miss) ** 2
        if not gain: break
        best = max(gain, key=gain.get); known.add(best); order.append((best, sum(1 for s in byn.values() if s <= known)))
    print("COVER", order)
    pickle.dump({"use": dict(use), "found": found, "drawn": drawn, "mats": mats, "names": names, "sh": sh}, open("/tmp/shade.pickle", "wb"))
