import sys, traceback
from board import *
WANT = {"STW": "f9e7857518f178f469f1e0b3bcf72fb3", "NAX": "75a741c7a6b9a2c48b505a808bf0f528", "TTN": "561434872abcf8e4cb94a43b01e99f87", "CATA": "e6c29e94d79a55344976d99587f78fbd"}
if __name__ == '__main__':
    D = Dia(); B = Board(D)
    for name, ref in WANT.items():
        try:
            n = D.nodes(ref); T = B.things(n); print("BOARD", name, len(n), "nodes", len(T), "things")
            for t in T:
                lo, hi = t["w"].min(0), t["w"].max(0)
                if lo[0] < 4 and hi[0] > -4 and lo[2] < 3 and hi[2] > -3:
                    main = t["q"]["tex"].get("_MainTex"); print("  THING", t["n"]["path"][-70:], "x", lo[0].round(1), hi[0].round(1), "y", lo[1].round(2), hi[1].round(2), "z", lo[2].round(1), hi[2].round(1), "|", t["q"]["name"], "|", t["q"]["shader"]["name"], t["queue"], main and (D.tex(main[0])["name"], D.tex(main[0])["size"], D.tex(main[0])["format"]), "lightmap" if t["n"].get("light") else "")
            shot(f"board-{name}", B.draw(T, (0., 0., 13., 9.75)))
        except Exception: traceback.print_exc(file=sys.stdout)
