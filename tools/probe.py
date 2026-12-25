"""Scratch: the first list of models."""
import collections, json, pathlib, subprocess, sys, time
t = time.time(); subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=False); print("TOOK", round(time.time() - t))
raw = pathlib.Path("/tmp/cache/diamonds-list.json").read_text(); d = json.loads(raw); import gzip; print("SIZE", len(raw), len(gzip.compress(raw.encode())))
def weight(x): return len(json.dumps(x, separators=(",", ":")))
print("PARTS", {k: weight(v) for k, v in d.items()}); by = {i: c for c, i in reversed(d["cards"].items())}
for i, m in enumerate(d["models"]): print("MODEL", by[i], weight(m), "length", m["length"], "idle", m.get("idle"), "rec", [(r["points"], r["frames"], r["rate"], r["span"]) for r in m["recordings"]], "things", len(m["things"]), "moving", sum(isinstance(t["at"][0], list) for t in m["things"]), "every", [t["every"] for t in m["things"] if "every" in t], "when", [t["when"] for t in m["things"] if "when" in t], [k for k in ("plane", "wall") if k in m])
steps = collections.Counter(k for m in d["models"] for t in m["things"] for k in t["paint"]); print("STEPS", steps); print("BLENDS", collections.Counter(str(t.get("blend")) for m in d["models"] for t in m["things"]).most_common(20)); print("CULL", collections.Counter(t.get("cull", 2) for m in d["models"] for t in m["things"]))
for want in ("TIME_609", "DINO_430", "EDR_493"): print("SHOW", want, json.dumps(d["models"][d["cards"][want]])[:6000])
