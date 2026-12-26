"""Scratch: the flow of some entrances, and what the common paint program is asked for."""
import collections, json, pickle, sys
import shade_probe
from game_files import Game
from game_parts import Parts
from unity_file import Reader
from spell_effects import Reading

def brief(v):
    if isinstance(v, float): return round(v, 3)
    if isinstance(v, dict): return {k: brief(x) for k, x in v.items() if x not in (None, "", [], {})} if "variable" not in v else "$" + str(v["variable"])
    if isinstance(v, (list, tuple)): return [brief(x) for x in v]
    return v
def flow(parts, n, most=60):
    thing = parts.numbered(n, "GameObject"); file = parts.file(thing[0]); r = Reading(file); names = {}
    def walk(p, path, depth):
        t = file.tree(p); names[p] = path + t["m_Name"]
        for c in file._components(p): names[c] = names[p]
        for ch in file.children(p): walk(ch, names[p] + "/", depth + 1)
    walk(thing[1], "", 0)
    def nm(v):
        if isinstance(v, tuple): return "@" + (names.get(v[1], "?").split("/")[-1] if not v[0] else "other")
        if isinstance(v, int) and not isinstance(v, bool) and v in names: return "@" + names[v].split("/")[-1]
        if isinstance(v, dict) and "variable" not in v: return {k: nm(x) for k, x in v.items()}
        if isinstance(v, list): return [nm(x) for x in v]
        return v
    m = r.effect(thing[1])["machine"]; print("FLOW", file.tree(thing[1])["m_Name"], "ways", m["ways"], "vars", {k: brief(nm(v)) for k, v in m["variables"].items() if v not in (None, 0, "", 0.0)})
    skip = {"m_SpellObject", "m_IsMinionSummonVO", "m_InstanceLimitMaximum", "m_LimitMaxOutOption", "m_InstanceLimited", "m_InstanceLimitedDuration", "m_IsKeywordVO", "m_SpatialBlend", "m_Pitch", "m_Category", "resetOnExit", "m_ResetOnExit", "realTime", "m_SkipSuppressEntitySoundCheck", "m_TemplateSource", "everyFrame", "lateUpdate"}
    for s, d in m["states"].items():
        print("  S", s, d["ways"])
        for a, g in d["does"]: print("     ", a, json.dumps({k: brief(nm(v)) for k, v in g.items() if k not in skip and v not in (None, "", {"variable": ""}, 0, False, [])}, default=str)[:300])
def main():
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()): shade_probe.main()
    d = pickle.load(open("/tmp/shade.pickle", "rb")); names = {k: d["names"].get(s, "?") for k, s in d["sh"].items()}
    words, second, floats, tex = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(); n = 0
    for k, m in d["mats"].items():
        if names.get(k) != "FX/CommonFX": continue
        n += 1; words.update(m["words"]); f = m["floats"]; second[round(f.get("_SecondTexture", 0))] += 1; tex.update(m["tex"])
        for a, b in f.items(): floats[a] += 1 if b else 0
    print("COMMON", n, words.most_common(60)); print("SECOND", second); print("TEX", tex.most_common(20)); print("FLOATS", floats.most_common(90))
    lit = collections.Counter(d["mats"][m]["name"] for g in d["drawn"].values() for k, mode, m in g if names.get(m) == "Universal Render Pipeline/Lit" and m in d["mats"]); print("LIT", lit.most_common(8))
    cards = {c: n for n, cs in d["use"].items() for c in cs}
    g = Game(); r = Reader(g); parts = Parts(g, r)
    for c in sys.argv[1:] or ["ICC_314", "TTN_960", "WW_373"]: print("CARD", c); flow(parts, cards[c])
