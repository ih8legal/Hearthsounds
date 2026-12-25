"""Scratch: describes a prefab in few words."""
def r(x): return round(x, 3) if isinstance(x, float) else x
def curve(c):
    s, k = c["minMaxState"], r(c["scalar"])
    def keys(m): return [[r(a["time"]), r(a["value"]), r(a["inSlope"]), r(a["outSlope"])] for a in m["m_Curve"]]
    return k if s == 0 else [r(c["minScalar"]), k] if s == 3 else {"x": k, "max": keys(c["maxCurve"])} if s == 1 else {"x": k, "max": keys(c["maxCurve"]), "min": keys(c["minCurve"])}
def rgba(c):
    if "rgba" in c: v = c["rgba"]; return [round((v >> s & 255) / 255, 2) for s in (0, 8, 16, 24)]
    return [r(c[k]) for k in "rgba"]
def gradient(g):
    n, m = g["m_NumColorKeys"], g["m_NumAlphaKeys"]
    return {"rgb": [[r(g[f"ctime{i}"] / 65535), *rgba(g[f"key{i}"])[:3]] for i in range(n)], "a": [[r(g[f"atime{i}"] / 65535), rgba(g[f"key{i}"])[3]] for i in range(m)]}
def color(c):
    s = c["minMaxState"]
    return rgba(c["maxColor"]) if s == 0 else gradient(c["maxGradient"]) if s == 1 else {"from": rgba(c["minColor"]), "to": rgba(c["maxColor"])} if s == 2 else {"min": gradient(c["minGradient"]), "max": gradient(c["maxGradient"]), "s": s}
def tidy(x, deep=0):
    if isinstance(x, dict):
        if "minMaxState" in x: return color(x) if "maxGradient" in x else curve(x)
        if set(x) == {"r", "g", "b", "a"}: return rgba(x)
        if set(x) == {"x", "y", "z"}: return [r(x[k]) for k in "xyz"]
        if set(x) == {"m_FileID", "m_PathID"}: return x["m_PathID"] or None
        return {k: tidy(v, deep + 1) for k, v in x.items() if v not in (0, None, [], False) or k == "minMaxState"}
    if isinstance(x, list): return [tidy(v, deep + 1) for v in x[:12]]
    return r(x)
class Look:
    def __init__(self, parts): self.parts = parts; self.seen = {}
    def material(self, thing):
        if thing is None: return None
        if thing in self.seen: return self.seen[thing]["name"]
        t = self.parts.tree(thing); s = t["m_SavedProperties"]; shader = self.parts.follow(thing[0], t["m_Shader"]); tex = {}
        try: sh = self.parts.tree(shader)["m_ParsedForm"]["m_Name"]
        except Exception as e: sh = repr(e)[:40]
        for k, v in s["m_TexEnvs"]:
            w = self.parts.follow(thing[0], v["m_Texture"])
            if w: x = self.parts.tree(w); tex[k] = (x["m_Name"], x.get("m_Width"), x.get("m_Height"), [r(v["m_Scale"][a]) for a in "xy"] + [r(v["m_Offset"][a]) for a in "xy"], w)
        self.seen[thing] = {"name": t["m_Name"], "shader": sh, "tex": tex, "colors": {k: rgba(v) for k, v in s["m_Colors"]}, "floats": {k: r(v) for k, v in s["m_Floats"]}}
        return t["m_Name"]
    def show(self, guid, width=1500):
        name, root = self.parts.numbered(guid, "GameObject"); file = self.parts.file(name); self.parts.start(name)
        def go(place, path):
            f = file.tree(place); path = path + "/" + f["m_Name"]; comps = [(file.kind(c["component"]["m_PathID"]), c["component"]["m_PathID"]) for c in f["m_Component"]]; t = next(file.tree(c) for k, c in comps if "Transform" in k)
            q = t["m_LocalRotation"]; print("NODE", path[-90:], "" if f["m_IsActive"] else "OFF", "at", tidy(t["m_LocalPosition"]), "turn", [r(q[a]) for a in "xyzw"], "size", tidy(t["m_LocalScale"]))
            for k, c in comps:
                if "Transform" in k: continue
                try: self.component(name, file, k, c, width)
                except Exception as e: print("  ODD", k, repr(e)[:200])
            for ch in t["m_Children"]: go(file.owner(ch["m_PathID"]), path)
        go(root, "")
    def component(self, name, file, k, c, width):
        t = file.tree(c)
        if k == "ParticleSystem":
            out = {a: tidy(t[a]) for a in ("lengthInSec", "simulationSpeed", "looping", "prewarm", "playOnAwake", "startDelay", "moveWithTransform", "scalingMode") if t.get(a) not in (0, None, False)}
            for a, v in t.items():
                if a.endswith("Module") and (v.get("enabled", 1) or a == "InitialModule"): out[a] = tidy({x: y for x, y in v.items() if x != "enabled"})
            print("  PARTICLES", str(out)[:width * 3])
        elif k.endswith("Renderer"):
            print("  " + k, "" if t["m_Enabled"] else "OFF", "order", t.get("m_SortingOrder"), "mode", t.get("m_RenderMode"), {a: r(t[a]) for a in ("m_VelocityScale", "m_LengthScale", "m_MaxParticleSize", "m_SortMode", "m_RenderAlignment", "m_NormalDirection") if a in t}, "mats", [self.material(self.parts.follow(name, m)) for m in t["m_Materials"]], [self.mesh(name, t.get(m)) for m in ("m_Mesh", "m_Mesh1") if t.get(m) and t[m]["m_PathID"]])
        elif k == "MeshFilter": print("  MESH", self.mesh(name, t["m_Mesh"]))
        elif k == "MonoBehaviour":
            s = self.parts.follow(name, t["m_Script"]); n = "?"
            try: n = self.parts.tree(s)["m_ClassName"]
            except Exception: pass
            if "fsm" in t: self.machine(t["fsm"], width)
            else: print("  SCRIPT", n, str(tidy({a: b for a, b in t.items() if a not in ("m_Script", "m_GameObject", "m_Enabled", "m_Name")}))[:width // 2])
        elif k in ("Animation", "Animator"): print("  " + k, str(tidy(t))[:400])
        else: print("  " + k, str(tidy(t))[:300])
    def mesh(self, name, ref):
        if not ref: return None
        w = self.parts.follow(name, ref); return w and (self.parts.tree(w)["m_Name"], w)
    def machine(self, f, width):
        print("  MACHINE", f["name"], "starts", f["startState"], "vars", str({a: [(tidy(x).get("name"), tidy(x).get("value")) for x in v] for a, v in f["variables"].items() if isinstance(v, list) and v and isinstance(v[0], dict)})[:width // 2])
        for s in f["states"]:
            a = s["actionData"]; names = [x.split(".")[-1] for x in a["actionNames"]]
            print("    STATE", s["name"], names, "->", [(x["fsmEvent"]["name"] if isinstance(x.get("fsmEvent"), dict) else "", x["toState"]) for x in s["transitions"]])
            starts = a.get("actionStartIndex", []); pn = a.get("paramName", [])
            for i, nm in enumerate(names):
                if i < len(starts): print("      ", nm, pn[starts[i]:starts[i + 1] if i + 1 < len(starts) else None][:16])
            print("      VALUES floats", [tidy(x).get("value", tidy(x).get("name")) if isinstance(x, dict) else r(x) for x in a.get("fsmFloatParams", [])][:40], "strings", [x.get("value") or x.get("name") for x in a.get("fsmStringParams", [])][:12], "bytes", len(a.get("byteData", [])))
    def materials(self):
        for thing, m in self.seen.items(): print("MATERIAL", thing, m["name"], "|", m["shader"], "|", m["tex"], "|", {k: v for k, v in m["colors"].items()}, "|", m["floats"])
