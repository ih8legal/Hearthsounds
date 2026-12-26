"""Scratch: what the paints with edges are told."""
import collections, json
import survey_probe as S
from diamond_models import Materials
def main(parts, cards, wanted):
    S.P = parts; seen = collections.defaultdict(list); props = {}
    for x, c in wanted.items():
        thing = parts.numbered(x, "GameObject")
        if not thing: continue
        name, root = thing; file = parts.file(name); nodes = []; S.walk(file, root, nodes); mats = Materials(parts)
        for path, place, t in nodes:
            for k in (k["component"]["m_PathID"] for k in t["m_Component"]):
                if file.kind(k) in ("MeshRenderer", "SkinnedMeshRenderer", "ParticleSystemRenderer"):
                    for r in file.tree(k)["m_Materials"]:
                        m = parts.follow(name, r)
                        try: q = m and mats[m]
                        except ValueError: continue
                        if q and "resnel" in q["shader"]:
                            seen[q["shader"]].append((c[0], path[-40:], {a: round(b, 3) for a, b in q["floats"].items() if "resnel" in a or a in ("_Intensity",)}, {a: [round(v, 2) for v in b] for a, b in q["colors"].items() if "olor" in a}))
                            if q["shader"] not in props:
                                sh = parts.follow(m[0], q["tree"]["m_Shader"]); props[q["shader"]] = [(p["m_Name"], p.get("m_Description"), p["m_Type"], [p[f"m_DefValue[{i}]"] for i in range(3)]) for p in parts.tree(sh)["m_ParsedForm"]["m_PropInfo"]["m_Props"] if "resnel" in p["m_Name"] or p["m_Name"] == "_Intensity"]
        if len(parts._files) > 25: parts._files.clear()
    for s, rows in seen.items(): print("SHADER", s, len(rows), props[s]); [print("   ", json.dumps(r)) for r in rows[:14]]
