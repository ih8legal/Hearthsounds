"""Scratch: what the shadows' textures look like."""
from like import *
L = Like(); out = []
def tex(n):
    file, w, h, kind, across, up, *place = L.d["textures"][n]; raw = L.fetch(file, place)
    from app_like import dxt
    im = dxt(raw, w, h, kind == 12) if kind in (10, 12) else np.frombuffer(raw, np.uint8).reshape(h, w, -1)
    return np.dstack([im, np.full((h, w), 255, np.uint8)]) if im.shape[2] == 3 else im
for kind, cond in (("LOCATION", "cost"), ("MINION", "runes"), ("MINION", "tradeable"), ("MINION", "classes"), ("MINION", "faction"), ("SPELL", "elite"), ("WEAPON", "elite")):
    for p in L.d["frames"][kind]["golden" if kind == "SPELL" else "normal"]["parts"]:
        if p["paint"] in ("shadow", "stain") and cond in p.get("only", ()):
            t = p["textures"][0]; n = t[0] if t[0] >= 0 else L.d["classes"][kind]["MAGE"][0]; im = tex(n)
            if p["mesh"] >= 0:
                m = L.d["meshes"][p["mesh"]]; piece, start, count, each = m["points"]; raw = np.frombuffer(L.piece(piece), np.uint8)[start:start + count * each].reshape(count, each); at, size = m["uv"]; uv = raw[:, at:at + 2 * size].copy().view("<f4" if size == 4 else "<f2").astype(float)
            else: uv = np.array([[0, 0], [1, 1]], float)
            uv = uv * t[1:3] + t[3:5]; h, w = im.shape[:2]; lo, hi = uv.min(0), uv.max(0); print("SHADOW", kind, cond, "texture", n, L.d["textures"][n][1:6], "uv", lo.round(3), hi.round(3), "color", p["colors"])
            x0, x1 = (np.array([lo[0], hi[0]]) % 1.0001 * w).astype(int); y0, y1 = (np.array([lo[1], hi[1]]) % 1.0001 * h).astype(int); x0, x1 = min(x0, x1), max(x0, x1); y0, y1 = min(y0, y1), max(y0, y1)
            c = im[y0:max(y1, y0 + 2), x0:max(x1, x0 + 2)][::-1]; c = np.hstack([c[..., :3], np.full((c.shape[0], 4, 3), (255, 0, 0), np.uint8), np.repeat(c[..., 3:], 3, 2)]); print("VALUES", c[0, 0], c[c.shape[0] // 2, c.shape[1] // 4]); out.append(cv2.resize(c, (420, 200), interpolation=cv2.INTER_AREA))
shot("shadows", Image.fromarray(np.vstack([np.hstack(out[i:i + 3] + [np.zeros((200, 420, 3), np.uint8)] * (3 - len(out[i:i + 3]))) for i in range(0, len(out), 3)])))
