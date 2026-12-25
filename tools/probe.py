"""Scratch: try the real tool."""
import base64, collections, json, lzma, subprocess, sys, time
import os; os.makedirs("/tmp/cache", exist_ok=True); t = time.time(); r = subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/game-frames.json"]); print("TOOK", round(time.time() - t), r.returncode)
text = open("/tmp/cache/game-frames.json").read(); d = json.loads(text)
print("LENGTH", {k: len(json.dumps(v)) for k, v in d.items()}, "packed", len(lzma.compress(text.encode())))
size = collections.Counter(); 
for p in d["pieces"]: size[p[0]] += p[2]
print("PIECES", len(d["pieces"]), "bytes", sum(size.values()), "files", len(size)); print("MESHES", len(d["meshes"]), "TEXTURES", len(d["textures"]), collections.Counter((t[1], t[2], t[3]) for t in d["textures"]))
b = base64.b64encode(lzma.compress(text.encode())).decode(); print("BLOB-BEGIN frames")
for i in range(0, len(b), 4000): print(b[i:i + 4000])
print("BLOB-END")
