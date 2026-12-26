"""Scratch: prints what is in a prefab."""
import json
from model_machine import LISTS

ALL = dict(LISTS) | {17: "fsmBoolParams", 19: "fsmObjectParams", 21: "fsmGameObjectParams", 23: "fsmEventParams", 24: "fsmEventTargetParams", 27: "fsmPropertyParams", 28: "fsmVector3Params", 29: "fsmVector2Params", 30: "fsmColorParams", 31: "fsmRectParams"}

class Looker:
    def __init__(self, parts): self.parts, self.classes = parts, {}
    def script(self, name, tree):
        s = tree["m_Script"]; key = (name if not s["m_FileID"] else self.parts.file(name).outside[s["m_FileID"] - 1], s["m_PathID"])
        if key not in self.classes:
            about = self.parts.follow(name, s)
            try: self.classes[key] = self.parts.tree(about)["m_ClassName"] if about else str(key)
            except Exception as e: self.classes[key] = f"{key}"
        return self.classes[key]
    def name(self, name, ref):
        if not isinstance(ref, dict) or not ref.get("m_PathID"): return None
        try:
            t = self.parts.follow(name, ref)
            if not t: return f"?{ref}"
            kind = self.parts.kind(t); tree = self.parts.tree(t)
            if "m_Name" in tree: return f"{tree['m_Name']}<{kind}>"
            if "m_GameObject" in tree: return f"{self.parts.tree((t[0], tree['m_GameObject']['m_PathID']))['m_Name']}.<{kind}>"
            return f"<{kind}>"
        except Exception as e: return f"!{e}"
    def short(self, name, v, depth=0):
        if isinstance(v, dict):
            if set(v) == {"m_FileID", "m_PathID"}: return self.name(name, v)
            if "curve" in v and isinstance(v["curve"], dict): return f"curve[{len(v['curve'].get('m_Curve', []))}]"
            if "useVariable" in v:
                if v["useVariable"]: return "$" + v.get("name", "?")
                w = v.get("value"); return self.short(name, w, depth + 1)
            if "ownerOption" in v: return "own" if not v["ownerOption"] else self.short(name, v["gameObject"], depth + 1)
            if depth > 3: return "{..}"
            return {k: self.short(name, x, depth + 1) for k, x in v.items() if x not in (None, "", [], {}) and k not in ("tooltip", "showInInspector", "networkSync")}
        if isinstance(v, list): return [self.short(name, x, depth + 1) for x in v[:8]] + (["..."] if len(v) > 8 else [])
        if isinstance(v, float): return round(v, 4)
        return v
    def machine(self, name, fsm, pad):
        vars_ = fsm.get("variables", {})
        named = {k: [(x["name"], self.short(name, x.get("value"))) for x in v] for k, v in vars_.items() if isinstance(v, list) and v and isinstance(v[0], dict) and "name" in v[0]}
        print(pad, "FSM", fsm.get("name"), "start", fsm.get("startState"), "global", [(g["fsmEvent"]["name"], g["toState"]) for g in fsm.get("globalTransitions", [])], str(named)[:900])
        for st in fsm.get("states", []):
            print(pad, "  STATE", st["name"], "->", [(w["fsmEvent"]["name"], w["toState"]) for w in st["transitions"]])
            d = st["actionData"]; ends = [*d["actionStartIndex"][1:], len(d["paramName"])]
            for i, (a, first, last) in enumerate(zip(d["actionNames"], d["actionStartIndex"], ends)):
                given = {}
                for p in range(first, last):
                    kind = d["paramDataType"][p]; rows = d.get(ALL.get(kind, ""), ()); at = d["paramDataPos"][p]
                    given[d["paramName"][p] or f"_{p}"] = self.short(name, rows[at]) if 0 <= at < len(rows) else f"#{kind}@{at}"
                print(pad, "    ", "" if d["actionEnabled"][i] else "(off)", a.split(".")[-1], json.dumps(given, default=str)[:420])
    def show(self, thing, depth=0, most=400, path=""):
        name, place = thing; file = self.parts.file(name); tree = file.tree(place); pad = "  " * depth
        print(pad + ("+ " if tree["m_IsActive"] else "- ") + tree["m_Name"])
        for c in (x["component"]["m_PathID"] for x in tree["m_Component"]):
            kind = file.kind(c)
            if kind in ("Transform", "RectTransform"):
                t = file.tree(c); p, q, s = (list(t[f"m_Local{f}"].values()) for f in ("Position", "Rotation", "Scale"))
                if depth and (any(abs(v) > 1e-4 for v in p) or any(abs(v - 1) > 1e-4 for v in s)): print(pad, "  at", [round(v, 3) for v in p], "size", [round(v, 3) for v in s])
                below = [file.owner(ch["m_PathID"]) for ch in t["m_Children"]]
            elif kind == "MonoBehaviour":
                t = file.tree(c); what = self.script(name, t)
                if isinstance(t.get("fsm"), dict): self.machine(name, t["fsm"], pad)
                else: print(pad, "  SCRIPT", what, json.dumps(self.short(name, {k: v for k, v in t.items() if k not in ("m_GameObject", "m_Script", "m_Name", "m_EditorHideFlags", "m_ObjectHideFlags", "m_Enabled")}), default=str)[:1200])
            elif kind == "AudioSource":
                t = file.tree(c); print(pad, "  AUDIO", self.name(name, t.get("m_audioClip") or t.get("m_Resource")), {k: self.short(name, t[k]) for k in ("m_PlayOnAwake", "m_Volume", "m_Pitch", "Loop", "m_Enabled") if k in t})
            elif kind == "ParticleSystem":
                t = file.tree(c); e = t["EmissionModule"]; i = t["InitialModule"]
                print(pad, "  PARTICLES", "lasts", round(t["lengthInSec"], 2), "loop", t["looping"], "awake", t["playOnAwake"], "delay", round(t["startDelay"]["scalar"], 2), "life", round(i["startLifetime"]["scalar"], 2), "speed", round(i["startSpeed"]["scalar"], 2), "size", round(i["startSize"]["scalar"], 2), "rate", round(e["rateOverTime"]["scalar"], 1) if e["enabled"] else "off", "bursts", [(round(b["time"], 2), b["countCurve"]["scalar"]) for b in e["m_Bursts"][:4]], "shape", t["ShapeModule"]["type"] if t["ShapeModule"]["enabled"] else None)
            elif kind in ("MeshRenderer", "ParticleSystemRenderer", "SkinnedMeshRenderer", "TrailRenderer", "LineRenderer"):
                t = file.tree(c); print(pad, " ", kind, "on" if t["m_Enabled"] else "OFF", [self.name(name, m) for m in t["m_Materials"]], "order", t.get("m_SortingOrder"))
            elif kind == "MeshFilter": print(pad, "  mesh", self.name(name, file.tree(c)["m_Mesh"]))
            elif kind in ("Animator", "PlayableDirector", "Animation"):
                t = file.tree(c); print(pad, " ", kind, "on" if t["m_Enabled"] else "OFF", {k: self.short(name, t[k]) for k in ("m_Controller", "m_PlayableAsset", "m_InitialState", "m_WrapMode", "m_Animation", "m_PlayAutomatically", "m_CullingMode") if k in t})
            else: print(pad, " ", kind)
        for ch in below:
            if most: self.show((name, ch), depth + 1, most)
