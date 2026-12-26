import json, subprocess, sys, time
if __name__ == '__main__':
    t = time.time(); r = subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/frames-new.json"], capture_output=True, text=True); print("RAN", r.returncode, round(time.time() - t), "s", r.stdout[-600:], r.stderr[-1500:])
    d = json.load(open("/tmp/frames-new.json")); print("BOARDS", len(d["boards"]), {k: d["textures"][v] for k, v in list(d["boards"].items())[:4]}); print("CRACKS", d["textures"][d["cracks"]], "DUST", d["textures"][d["dust"]]); print("SIZE", len(json.dumps(d)))
