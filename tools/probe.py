"""Scratch: prints the two drawing lists, to try the app's reading of them."""
import base64, gzip, json, pathlib, subprocess, sys
subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames-d.json"], check=True)
subprocess.run([sys.executable, "tools/diamond_models.py", "--out", "/tmp/cache/diamonds-list.json"], check=True)
for name in ("game-frames-d", "diamonds-list"):
    raw = pathlib.Path(f"/tmp/cache/{name}.json").read_bytes()
    text = base64.b64encode(gzip.compress(raw, 9)).decode()
    print("SIZE", name, len(raw), len(text))
    for i in range(0, len(text), 8000):
        print(f"LIST {name} {i // 8000} {text[i:i + 8000]}")
