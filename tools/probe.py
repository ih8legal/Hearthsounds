"""Scratch: how the places of a diamond model's points are stored in its texture."""
import json, sys
import numpy as np
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
def main():
    np.set_printoptions(precision=5, suppress=True, linewidth=220)
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    models = {"AV_100": "ddd71056be113ec44bf77e7a685f6dfb", "BE_557": "afc994f689176e942b79cc871c030493", "TIME_609": "e92eb181fe234ef43a1589391e183e6a"}
    import UnityPy
    for card, guid in models.items():
        name, root = parts.numbered(guid); file = parts.file(name); stack = [root]
        while stack:
            f = file.tree(stack.pop()); mesh = va = None
            for c in (c["component"]["m_PathID"] for c in f["m_Component"]):
                kind = file.kind(c); t = file.tree(c) if kind else None
                if kind == "Transform": stack += [file.owner(x["m_PathID"]) for x in t["m_Children"]]
                if kind == "MeshFilter": mesh = parts.follow(name, t["m_Mesh"])
                if kind == "MonoBehaviour" and "AnimationTexture" in t: va = t
            if not (mesh and va): continue
            m = parts.tree(mesh); vd = m["m_VertexData"]; n = vd["m_VertexCount"]
            ch = vd["m_Channels"]; size = {0: 4, 1: 2, 2: 1}; stride = (max(c["offset"] + size[c["format"]] * (c["dimension"] & 15) for c in ch if c["dimension"]) + 3) // 4 * 4
            data = bytes(vd["m_DataSize"])
            if m["m_StreamData"]["path"]:
                start = parts.start(mesh[0]); print("STREAMED", m["m_StreamData"]); 
                raw = parts.file(mesh[0]); env = raw._things[mesh[1]].assets_file; from UnityPy.helpers.ResourceReader import get_resource_data
                s = m["m_StreamData"]; data = get_resource_data(s["path"], env, s["offset"], s["size"])
            v = np.frombuffer(data, np.uint8)[: n * stride].reshape(n, stride); get = lambda i: v[:, ch[i]["offset"]:ch[i]["offset"] + size[ch[i]["format"]] * ch[i]["dimension"]].copy().view({0: "<f4", 1: "<f2"}[ch[i]["format"]]).astype(float)
            pos, uv, uv2 = get(0), get(4), get(5)
            tex = parts.follow(name, va["AnimationTexture"]); T = parts.file(tex[0])._things[tex[1]].read(); W, H = T.m_Width, T.m_Height; img = np.frombuffer(T.get_image_data() if hasattr(T, "get_image_data") else T.image_data, np.uint8)[: W * H * 4].reshape(-1, 4)
            print("MODEL", card, f["m_Name"], n, "points stride", stride, "vertexcount", va["VertexCount"], "frames", va["RecordedFrameCount"], "tex", W, H, img.shape, "aabb", {k: list(x.values()) for k, x in m["m_LocalAABB"].items()})
            print("UV2", uv2[:12].tolist(), uv2.min(0), uv2.max(0), "unique", len(np.unique(uv2.round(6), axis=0))); print("POS", pos[:12].tolist())
            print("UV", uv.min(0), uv.max(0))
            import itertools
            N, F = va["VertexCount"], va["RecordedFrameCount"]; td = img.reshape(H, W, 4)[::-1].astype(float); rows = -(-N * F // W); idx = np.round(uv2[:, 0] * N - 0.5).astype(int)
            dec = lambda p, i: (p[..., i] + p[..., i + 1] / 255) / 255
            A, B = td[:rows].reshape(-1, 4)[: N * F].reshape(F, N, 4), td[rows + 1: 2 * rows + 1].reshape(-1, 4)[: N * F].reshape(F, N, 4)
            d = np.stack([dec(A, 0), dec(A, 2), dec(B, 0)], 2) - 0.5; w = dec(B, 2)
            print("W", np.unique(w.round(5))[:12], "per frame", [np.unique(w[f].round(5))[:3].tolist() for f in range(0, F, max(F // 10, 1))]); print("SPAN", d.min((0, 1)), d.max((0, 1)), "typical", np.abs(d).mean((0, 1)))
            ib = np.frombuffer(bytes(m["m_IndexBuffer"]), "<u4" if m["m_IndexFormat"] else "<u2").astype(int); tri = ib[: len(ib) // 3 * 3].reshape(-1, 3); e = np.vstack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]); E0 = pos[e[:, 0]] - pos[e[:, 1]]; L = np.linalg.norm(E0, axis=1)
            res = []
            for perm in itertools.permutations(range(3)):
                for sign in itertools.product((1, -1), repeat=3):
                    ks = []
                    for f in range(1, F, max(F // 25, 1)):
                        D = (d[f][idx][:, perm] * sign); De = D[e[:, 0]] - D[e[:, 1]]; q = (De ** 2).sum(1); ok = q > np.quantile(q, .6)
                        ks.append(-2 * (E0 * De).sum(1)[ok] / q[ok])
                    k = np.concatenate(ks); k = k[(k > .02) & (k < 50)]
                    if len(k) < 100: continue
                    h, edges = np.histogram(np.log(k), 200); top = h.argmax(); res.append((h[top] / len(k), round(float(np.exp((edges[top] + edges[top + 1]) / 2)), 4), perm, sign, len(k)))
            res.sort(reverse=True); print("SCALE", res[:6])
            sc = res[0][1]; perm, sign = res[0][2], res[0][3]
            for f in range(0, F, max(F // 8, 1)): P = pos + sc * d[f][idx][:, perm] * sign; Ln = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1); print("FRAME", f, "box", P.min(0).round(4).tolist(), P.max(0).round(4).tolist(), "edges change", round(float(np.median(np.abs(Ln / L - 1))), 4))
main()
