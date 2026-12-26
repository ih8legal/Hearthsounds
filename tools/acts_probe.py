"""Scratch: the parameters of every action in the entrances of minions."""
import collections, json, pickle
import shade_probe
from game_files import Game, check, unpack
from game_parts import Parts
from spell_effects import Reading
from unity_file import Reader, UnityFile
def job(j):
    entry, stored, wanted, unity = j; file = UnityFile(check(entry, unpack(stored)), unity); out = {}
    for n in wanted:
        roots = [p for p in file.together.get(n, []) if file.kind(p) == "GameObject"]
        if roots:
            e = Reading(file).effect(roots[-1]); out[n] = (e["machine"], sorted(e["parts"]))
    return out
def brief(v):
    if isinstance(v, float): return round(v, 3)
    if isinstance(v, dict): return {k: brief(x) for k, x in v.items() if k != "keys" and x not in (None, "", [], {})} if "variable" not in v else "$" + str(v["variable"])
    if isinstance(v, tuple): return "@"
    if isinstance(v, list): return [brief(x) for x in v]
    if isinstance(v, int) and not isinstance(v, bool) and abs(v) > 1e9: return "@own"
    return v
def main():
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()): shade_probe.main()
    d = pickle.load(open("/tmp/shade.pickle", "rb")); g = Game(); r = Reader(g); parts = Parts(g, r); found = {}
    for _, got in r.many("Machines", set(d["use"]), parts.where, job): found |= got
    ex, count, vals = {}, collections.Counter(), collections.defaultdict(lambda: collections.defaultdict(collections.Counter)); ways, pp = collections.Counter(), collections.Counter()
    for m, p in found.values():
        pp[" ".join(p)] += 1
        if not m: ways["none"] += 1; continue
        ways[" ".join(sorted(m["ways"]))] += 1
        for s in m["states"].values():
            for a, given in s["does"]:
                count[a] += 1; ex.setdefault(a, {})
                for k, v in given.items():
                    b = brief(v)
                    if k not in ex[a] or ex[a][k] in (None, "", "$None", 0, False, 0.0, "$"): ex[a][k] = b
    print("WAYS", ways.most_common(20)); print("PARTS", pp.most_common(12))
    skip = {"m_SpellObject", "m_IsMinionSummonVO", "m_InstanceLimitMaximum", "m_LimitMaxOutOption", "m_InstanceLimited", "m_InstanceLimitedDuration", "m_IsKeywordVO", "m_SpatialBlend", "m_Pitch", "m_Category", "resetOnExit", "m_ResetOnExit", "realTime", "m_SkipSuppressEntitySoundCheck", "m_TemplateSource"}
    for a, n in count.most_common(120): print("ACT", a, n, json.dumps({k: v for k, v in ex[a].items() if k not in skip}, default=str)[:330])
