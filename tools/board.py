"""Scratch: the game's boards from above."""
import sys, traceback
import numpy as np, moderngl
from PIL import Image
from dia import Dia, shot
VERT = "#version 330\nin vec3 at; in vec2 a; in vec2 b; in vec4 tint; uniform vec4 view; out vec2 uv; out vec2 uv2; out vec4 col; void main() { uv = a; uv2 = b; col = tint; gl_Position = vec4((at.x - view.x) / view.z, (at.z - view.y) / view.w, -at.y / 60., 1.); }"
FRAG = "#version 330\nin vec2 uv; in vec2 uv2; in vec4 col; uniform sampler2D MainTex; uniform sampler2D Light; uniform float lit; uniform vec4 MainTex_ST; uniform vec4 Color; uniform float cut; out vec4 o; void main() { vec4 t = texture(MainTex, uv * MainTex_ST.xy + MainTex_ST.zw) * Color; if (t.a < cut) discard; o = t; }"
BLEND = {0: moderngl.ZERO, 1: moderngl.ONE, 2: moderngl.DST_COLOR, 3: moderngl.SRC_COLOR, 4: moderngl.ONE_MINUS_DST_COLOR, 5: moderngl.SRC_ALPHA, 6: moderngl.ONE_MINUS_SRC_COLOR, 7: moderngl.DST_ALPHA, 8: moderngl.ONE_MINUS_DST_ALPHA, 10: moderngl.ONE_MINUS_SRC_ALPHA}
QUEUE = {"Background": 1000, "Geometry": 2000, "AlphaTest": 2450, "Transparent": 3000, "Overlay": 4000}
class Board:
    def __init__(self, D, size=(960, 720)):
        self.D, self.size = D, size; g = self.gl = moderngl.create_standalone_context(backend="egl"); self.p = g.program(vertex_shader=VERT, fragment_shader=FRAG); self.fbo = g.framebuffer([g.texture(size, 4)], g.depth_renderbuffer(size)); self.t = {}
    def tex(self, thing):
        if thing not in self.t:
            t = self.D.tex(thing); x = self.gl.texture(t["size"], 4, t["image"][::-1].tobytes()); x.repeat_x, x.repeat_y = t["wrap"][0] == 0, t["wrap"][1] == 0; x.build_mipmaps(); x.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); x.anisotropy = 8; self.t[thing] = x
        return self.t[thing]
    def queue(self, q):
        if q["queue"] > 0: return q["queue"]
        tags = q["shader"]["tags"]; tags = dict(tags["tags"] if isinstance(tags, dict) else tags) if tags else {}; k = tags.get("QUEUE", tags.get("Queue", "Geometry")); base, _, more = k.partition("+"); base, _, less = base.partition("-")
        return QUEUE.get(base, 2000) + int(more or 0) - int(less or 0)
    def things(self, nodes):
        out = []
        for n in nodes:
            if not (n["on"] and n.get("draw") and n.get("mesh")): continue
            try: m = self.D.mesh(n["mesh"])
            except Exception as e: print("NO MESH", n["path"], e); continue
            w = (n["m"] @ np.c_[m["pos"], np.ones(m["n"])].T).T[:, :3]
            for k, x in enumerate(n["mats"]):
                q = self.D.mat(x)
                if q and k < len(m["subs"]): out.append({"n": n, "m": m, "w": w, "k": k, "q": q, "queue": self.queue(q)})
        return sorted(out, key=lambda t: (t["queue"], t["n"].get("order") or 0))
    def draw(self, things, view, keep=lambda t: True):
        g = self.gl; self.fbo.use(); self.fbo.color_mask = (True,) * 4; self.fbo.depth_mask = True; self.fbo.clear(0.1, 0.1, 0.1, 1, depth=1.); g.enable(g.DEPTH_TEST); g.depth_func = "<="; g.disable(g.CULL_FACE); self.p["view"].value = view
        for t in things:
            if not keep(t): continue
            q, m, s = t["q"], t["m"], t["q"]["shader"]; main = q["tex"].get("_MainTex")
            if not main: continue
            data = np.hstack([t["w"], m["uv"], m["uv2"], m["col"]]).astype("f4"); self.tex(main[0]).use(0); self.p["MainTex_ST"].value = tuple(main[1] + main[2]); c = q["c"].get("_Color", [1, 1, 1, 1]); self.p["Color"].value = tuple(c)
            b = s["passes"][0]["blend"] if s and s["passes"] else [1, 0, 1, 0]; num = lambda v: q["f"].get(v, 1) if isinstance(v, str) else v; src, dst = int(num(b[0])), int(num(b[1])); on = (src, dst) != (1, 0)
            (g.enable if on else g.disable)(g.BLEND); g.blend_func = (BLEND.get(src, moderngl.ONE), BLEND.get(dst, moderngl.ZERO)); self.p["cut"].value = q["f"].get("_Cutoff", 0) if t["queue"] in range(2400, 2600) else 0.; self.fbo.depth_mask = not on
            vbo, ibo = g.buffer(data.tobytes()), g.buffer(m["subs"][t["k"]].astype("u4").tobytes()); names = [("3f", "at"), ("2f", "a"), ("2f", "b"), ("4f", "tint")]
            vao = g.vertex_array(self.p, [(vbo, " ".join(a if b_ in self.p else {"3f": "12x", "2f": "8x", "4f": "16x"}[a] for a, b_ in names), *[b_ for _, b_ in names if b_ in self.p])], ibo); vao.render(); vao.release(); vbo.release(); ibo.release()
        self.fbo.depth_mask = True; return Image.fromarray(np.frombuffer(self.fbo.read(components=4), np.uint8).reshape(self.size[1], self.size[0], 4)[::-1])
