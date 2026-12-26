"""Scratch: the settings of the paint programs that entrances use."""
import collections, contextlib, io, json, pickle
import shade_probe
from diamond_models import Materials
from game_files import Game
from game_parts import Parts
from unity_file import Reader
def main():
    with contextlib.redirect_stdout(io.StringIO()): shade_probe.main()
    d = pickle.load(open("/tmp/shade.pickle", "rb")); g = Game(); r = Reader(g); parts = Parts(g, r); M = Materials(parts)
    use, mats = collections.Counter(), collections.defaultdict(collections.Counter)
    for got in d["drawn"].values():
        for k, mode, m in got: n = d["names"].get(d["sh"].get(m)); use[n] += 1; mats[n][m] += 1
    for name, n in use.most_common(75):
        if not name or name == "FX/CommonFX": continue
        vary, count = collections.defaultdict(collections.Counter), 0
        some = [m for m, _ in mats[name].most_common(14)]; q = None
        for m in some:
            try: q = M[m]
            except Exception as e: continue
            count += 1
            for k in q["defaults"]:
                v = q["floats"].get(k, q["colors"].get(k, q["defaults"][k])); vary[k][json.dumps([round(x, 2) for x in v] if isinstance(v, list) else round(v, 3))] += 1
            for k in q["textures"]: vary["T:" + k]["set"] += 1
            for w in q["keywords"]: vary["K:" + w]["on"] += 1
        if not q: print("PROG", name, n, "no material"); continue
        st = lambda s: s.get("name") if s.get("name") not in (None, "<noninit>") else s["val"]
        print("PROG", name, n, "queue", q["queue"], "blend", [st(b) for b in q["blend"]], "cull", st(q["cull"]), "z", st(q["writes"]), {k: (c.most_common(2) if len(c) > 1 else next(iter(c))) for k, c in vary.items() if k[:2] not in ("T:", "K:") and k not in ("_Cutoff",)}, "TEX", {k: (v, vary["T:" + k]["set"]) for k, v in q["empty"].items() if v or vary["T:" + k]["set"]}, "of", count, "KEYS", [k for k in vary if k.startswith("K:")])
