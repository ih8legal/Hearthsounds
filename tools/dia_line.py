"""Scratch: what a model's timeline switches on and off."""
import json
import numpy as np
from dia_time import curves
def hermite(keys, t):
    if not keys: return 0.
    if t <= keys[0]["time"]: return keys[0]["value"]
    for a, b in zip(keys, keys[1:]):
        if t <= b["time"]:
            d = b["time"] - a["time"]; s = (t - a["time"]) / d if d else 1; o, i = a["outSlope"], b["inSlope"]
            if abs(o) > 1e8 or abs(i) > 1e8 or o != o or i != i or str(o) in ("inf", "-inf") or str(i) in ("inf", "-inf"): return a["value"]
            return (2 * s**3 - 3 * s * s + 1) * a["value"] + (s**3 - 2 * s * s + s) * d * o + (3 * s * s - 2 * s**3) * b["value"] + (s**3 - s * s) * d * i
    return keys[-1]["value"]
class Line:
    def __init__(self, D, nodes):
        self.changes, self.idle, self.length, self.raw, self.active = [], None, None, [], []
        for n in nodes:
            d = n.get("PlayableDirector")
            if not (d and n["on"] and d["m_Enabled"]): continue
            name = n["file"]; a = D.parts.follow(name, d["m_PlayableAsset"])
            if not a: continue
            t = D.parts.tree(a); bind = {D.parts.follow(name, b["key"]): b["value"] for b in d["m_SceneBindings"]}; f = D.parts.file(name)
            def track(ref):
                x = D.parts.follow(a[0], ref); tr = D.parts.tree(x) if x else None
                if not tr or tr.get("m_Muted"): return
                sc = D.parts.follow(x[0], tr["m_Script"]); kind = D.parts.tree(sc)["m_ClassName"] if sc else "?"; b = bind.get(x); o = None
                if b and b["m_PathID"]: p = b["m_PathID"]; p = f.owner(p) if f.kind(p) != "GameObject" else p; o = f.tree(p)["m_Name"] if p else None
                for c in tr.get("m_Clips", []):
                    q = D.parts.follow(x[0], c["m_Asset"]); qt = D.parts.tree(q) if q else {}; s, l = c["m_Start"], c["m_Duration"]; self.length = max(self.length or 0, s + l)
                    if kind == "LooperTrack" and tr["m_Name"].lower().startswith("idle"): self.idle = (s, s + l)
                    if kind == "MaterialModifierTrack":
                        T = qt["template"]
                        for m in T["m_modifiers"]["m_array"]: self.changes.append({"on": o, "piece": T["m_materialIndex"], "key": m["key"], "from": s, "for": l, "how": m, "scale": c["m_TimeScale"], "in": c["m_ClipIn"]}); self.raw.append(m)
                    if kind == "ActivationTrack": self.active.append((o, s, s + l))
                for r in tr.get("m_Children", []): track(r)
            for r in t["m_Tracks"]: track(r)
    def at(self, name, piece, t):
        """the numbers that are different now: {property: value}"""
        out = {}
        for c in self.changes:
            if c["on"] == name and c["piece"] == piece and c["from"] <= t < c["from"] + c["for"]:
                h = c["how"]; k = (t - c["from"]) / c["for"]
                e = h["entryType"]
                if e == 1: f = h["floatValue"]; out[c["key"]] = f["value"] if f["type"] == 0 else hermite(f["curve"]["m_Curve"], k)
                elif e == 0: f = h["colorValue"]; out[c["key"]] = [*f["value"].values()] if f["type"] == 0 else gradient(f["gradient"], k)
                elif e in (2, 4): f = h["vectorValue" if e == 2 else "texturePropertiesValue"]; out[c["key"] + ("_ST" if e == 4 else "")] = [*f["value"].values()] if f["type"] == 0 else [hermite(q["m_Curve"], k) for q in f["curve"]]
        return out
def gradient(g, t):
    def on(keys, get):
        keys = sorted(keys, key=lambda k: k["time"])
        if not keys: return None
        if t <= keys[0]["time"]: return np.array(get(keys[0]), float)
        for a, b in zip(keys, keys[1:]):
            if t <= b["time"]: s = (t - a["time"]) / ((b["time"] - a["time"]) or 1); return np.array(get(a), float) * (1 - s) + np.array(get(b), float) * s
        return np.array(get(keys[-1]), float)
    c = on(g["colorKeys"], lambda k: [k["color"][x] for x in "rgb"]); a = on(g["alphaKeys"], lambda k: [k["alpha"]]); return [*(c if c is not None else (1, 1, 1)), *(a if a is not None else (1,))]
