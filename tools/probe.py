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
            for r in (0, 1, 2, 3): print("PIXELS", r, img[r * va["VertexCount"]: r * va["VertexCount"] + 10].tolist())
            used = np.nonzero(img.any(1))[0]; print("USED", used.min(), used.max(), "of", W * H, "per frame", (used.max() + 1) / va["VertexCount"] / va["RecordedFrameCount"]); print("ALPHA", np.unique(img[:, 3])[:20], "MEAN", img[: va["VertexCount"]].mean(0), img[va["VertexCount"]: 2 * va["VertexCount"]].mean(0))
            np.savez_compressed(f"/tmp/cache/vat-{card}.npz", pos=pos, uv=uv, uv2=uv2, img=img)
main()
