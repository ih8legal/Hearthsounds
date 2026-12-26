import sys, traceback, re
import numpy as np
from PIL import Image, ImageDraw
from dia import Dia, shot
if __name__ == '__main__':
    D = Dia(); dbf = D.reader.one("dbf.unity3d"); boards = {}
    for t in dbf.scripts({"BOARD"}):
        for r in next(r for r in t.values() if isinstance(r, list)):
            m = re.match(r"(.+)\.prefab:([0-9a-f]{32})", str(r.get("m_prefab") or ""))
            if m and "Mercenaries" not in m[1] and m[1] != "XXX": boards[m[1]] = m[2]
    cells = []
    for name, ref in sorted(boards.items()):
        try:
            got = [n for n in D.nodes(ref) if n.get("mesh") and re.search("play_?surface", n["path"], re.I)]
            line = []
            for n in got[:6]:
                for q in map(D.mat, n["mats"]):
                    main = q and q["tex"].get("_MainTex")
                    if main:
                        t = D.tex(main[0]); m = D.mesh(n["mesh"]); line.append((n["path"].split("/")[-1], n["on"] and n.get("draw"), q["name"], t["name"], t["size"], t["format"], "uv", m["uv"].min(0).round(3).tolist(), m["uv"].max(0).round(3).tolist(), main[1:], q["shader"]["name"], {k: v for k, v in q["c"].items() if k == "_Color"}))
            print("SURFACE", name, line[:2], flush=True)
            if line:
                n = next(n for n in got if any(q and q["tex"].get("_MainTex") for q in map(D.mat, n["mats"]))); q = next(q for q in map(D.mat, n["mats"]) if q and q["tex"].get("_MainTex")); im = Image.fromarray(D.tex(q["tex"]["_MainTex"][0])["image"]).convert("RGB").resize((512, 256), Image.LANCZOS); ImageDraw.Draw(im).text((8, 6), name, fill=(255, 255, 0)); cells.append(im)
        except Exception: print("SURFACE", name, "failed"); traceback.print_exc(file=sys.stdout)
    for s in range(0, len(cells), 12):
        part = cells[s:s + 12]; sheet = Image.new("RGB", (512 * 3, 256 * -(-len(part) // 3)))
        for i, im in enumerate(part): sheet.paste(im, (i % 3 * 512, i // 3 * 256))
        shot(f"surfaces-{s // 12}", sheet, 80)
