"""Scratch: what decides the colors of a frame."""
import base64, json, lzma
from collect import load
d = load()
def plain(o): return o if isinstance(o, (str, int, float, bool, type(None))) else str(type(o))
print("ODD", d["odd"]); print("SIZES", {k: len(v) for k, v in d.items() if isinstance(v, dict)})
info = {"prefabs": d["prefabs"], "materials": d["materials"], "textures": {k: {a: b for a, b in v.items() if a != "image"} for k, v in d["textures"].items()}, "meshes": {k: {"name": m["name"], "count": m["count"], "sub": m["sub"], "has": [x for x in m if x not in ("name", "count", "sub", "index")], "bones": m["bones"]} for k, m in d["meshes"].items()}, "refs": d["refs"], "tables": d["tables"], "fonts": {k: {a: (b if not isinstance(b, (list, bytes)) or len(b) < 50 else len(b)) for a, b in v.items()} for k, v in d["fonts"].items()}}
b = base64.b64encode(lzma.compress(json.dumps(info, default=plain).encode())).decode(); print("BLOB-BEGIN info")
for i in range(0, len(b), 4000): print(b[i:i + 4000])
print("BLOB-END")
