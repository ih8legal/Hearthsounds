"""Scratch: paints that turn out black."""
import json, os, subprocess, sys
if not os.path.exists("/tmp/cache/diamonds-list.json"): subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True)
from dia import Dia
from dia_all import every
from dia_draw import Painter as Models
d = json.load(open("/tmp/cache/diamonds-list.json")); D = Dia(); found = every(D); M = Models(D, 64)
def brief(x): return {k: brief(v) for k, v in x.items()} if isinstance(x, dict) else [x[0], f"... {len(x)} moments", x[-1]] if isinstance(x, list) and x and isinstance(x[0], list) else x
for card in ("TIME_103", "BE_557"):
    m = d["models"][d["cards"][card]]
    for t in m["things"]: print("THING", card, json.dumps({k: brief(v) if k != "paint" else brief(v) for k, v in t.items()})[:1300])
    for t in M.things(D.nodes(found[card]["guid"])):
        q = t["mat"]
        if q["shader"]["name"] in ("FX/CommonFX",) or card == "BE_557": print("MATERIAL", card, t["node"]["name"], t["sub"], q["name"], q["shader"]["name"], q["keys"], {k: (D.tex(v[0])["name"], v[1] + v[2]) for k, v in q["tex"].items()}, {k: round(v, 3) for k, v in q["f"].items() if v}, {k: [round(x, 2) for x in v] for k, v in q["c"].items()})
