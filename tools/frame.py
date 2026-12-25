"""Scratch: draws a card's frame the way the game's parts say."""
import math, sys
import moderngl, numpy as np

VERT = """#version 300 es
precision highp float;
uniform mat4 place; uniform mat4 view;
in vec3 pos; in vec2 uv0; in vec2 uv1; in vec3 normal;
out vec2 a; out vec2 b; out vec3 n; out vec3 w;
void main() { a = uv0; b = uv1; n = mat3(place) * normal; vec4 p = place * vec4(pos, 1.0); w = p.xyz; gl_Position = view * p; }
"""
HEAD = """#version 300 es
precision highp float;
in vec2 a; in vec2 b; in vec3 n; in vec3 w; out vec4 o;
uniform sampler2D _MainTex; uniform vec4 _MainTex_ST; uniform vec4 _Color;
uniform sampler2D _SecondTex; uniform vec4 _SecondTex_ST; uniform vec4 _SecondTint; uniform float _BlendIntensity;
uniform vec4 _SecondColor; uniform float dual;
uniform sampler2D _ReflTex; uniform sampler2D _SpecTex; uniform float _ReflectionIntensity; uniform float _ReflectionRotation; uniform vec4 _ReflectionColor; uniform float _ReflectionFalloff; uniform vec4 _ReflectionFalloffColor; uniform float shine;
uniform vec4 _tint; uniform float _Intensity;
vec2 st(vec2 p, vec4 s) { return p * s.xy + s.zw; }
"""
FRAG = {
 "plain": "void main() { vec4 t = texture(_MainTex, st(a, _MainTex_ST)); o = vec4(t.rgb * _Color.rgb, 1.0); }",
 "alpha": "void main() { vec4 t = texture(_MainTex, st(a, _MainTex_ST)); o = t * _Color; }",
 "two": "void main() { vec4 t = texture(_MainTex, st(a, _MainTex_ST)) * _Color; vec4 s = texture(_SecondTex, st(b, _SecondTex_ST)); o = vec4(mix(t.rgb, t.rgb * s.rgb * _SecondTint.rgb * 2.0 * _BlendIntensity / 2.0, s.a * _SecondTint.a), 1.0); }",
 "tint": "void main() { vec4 t = texture(_MainTex, st(a, _MainTex_ST)); vec3 c = w.x < 0.0 || dual < 0.5 ? _Color.rgb : _SecondColor.rgb; o = vec4(t.rgb * c, 1.0); }",
 "shine": "void main() { vec4 t = texture(_MainTex, st(a, _MainTex_ST)) * _Color; vec3 s = texture(_SpecTex, st(a, _MainTex_ST)).rgb; vec3 r = texture(_ReflTex, a + n.xz * 0.5).rgb; o = vec4(t.rgb + shine * s * r * _ReflectionColor.rgb * _ReflectionIntensity, 1.0); }",
 "gem": "void main() { vec4 t = texture(_MainTex, st(a, _MainTex_ST)); o = vec4(t.rgb * _Color.rgb, 1.0); }",
 "multiply": "void main() { vec4 t = texture(_MainTex, st(a, _MainTex_ST)); o = vec4(mix(vec3(1.0), t.rgb * _Color.rgb, t.a), 1.0); }",
}
KINDS = {"Custom/Card/UnlitTextureReflection": "shine", "Custom/Card/UnlitDualClassTextureTint": "tint", "Custom/Card/Unlit_2Texture2uv": "two", "Hero/Diffuse/DiffuseAlphaMaskScroller": "gem", "Hero/Multiply/Multiply": "multiply", "Hero/Particle/Particle Multiply": "multiply", "Hero/Unlit_Transparent": "alpha"}

def matrix(place):
    (x, y, z), (qx, qy, qz, qw), (sx, sy, sz) = place
    r = np.array([[1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)], [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)], [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)]])
    m = np.eye(4); m[:3, :3] = r * np.array([sx, sy, sz]); m[:3, 3] = (x, y, z); return m

def walk(node, above, path=""):
    m = above @ matrix(node["place"]); path = path + "/" + node["name"]; yield path, node, m
    for b in node["below"]:
        yield from walk(b, m, path)

def shown(tree, show=(), hide=()):
    """(path, node, matrix) of what is switched on; `show` and `hide` override it by the end of the path."""
    def go(node, above, path):
        path += "/" + node["name"]
        on = node["active"]
        if any(path.endswith(s) for s in show): on = True
        if any(path.endswith(s) for s in hide): on = False
        if not on: return
        m = above @ matrix(node["place"]) if above is not None else np.eye(4)
        yield path, node, m
        for b in node["below"]: yield from go(b, m, path)
    yield from go(tree, None, "")

class Painter:
    def __init__(self, data, size=(800, 1100), box=(-1.35, 1.45, -1.75, 2.1), samples=4):
        self.d = data; self.gl = moderngl.create_standalone_context(backend="egl"); g = self.gl
        self.size = size; self.box = box
        self.progs = {k: g.program(VERT, HEAD + f) for k, f in FRAG.items()}
        self.fbo = g.framebuffer([g.renderbuffer(size, 4, samples=samples)], g.depth_renderbuffer(size, samples=samples)); self.flat = g.framebuffer([g.renderbuffer(size, 4)])
        self.tex, self.vao = {}, {}
        x0, x1, z0, z1 = box; v = np.zeros((4, 4))
        v[0, 0] = 2 / (x1 - x0); v[0, 3] = -(x1 + x0) / (x1 - x0); v[1, 2] = 2 / (z1 - z0); v[1, 3] = -(z1 + z0) / (z1 - z0); v[2, 1] = -0.25; v[3, 3] = 1; self.view = v
    def texture(self, k, image=None):
        if k not in self.tex:
            im = self.d["textures"][k]["image"] if image is None else image
            t = self.gl.texture((im.shape[1], im.shape[0]), 4, im[::-1].tobytes()); t.build_mipmaps(); t.anisotropy = 8.0
            w = self.d["textures"].get(k, {}).get("wrap", (1, 1)); t.repeat_x, t.repeat_y = w[0] == 0, w[1] == 0; self.tex[k] = t
        return self.tex[k]
    def mesh(self, k, prog):
        if (k, prog) not in self.vao:
            m = self.d["meshes"][k]; n = m["count"]; z = np.zeros((n, 2), "f4")
            data = np.hstack([m["pos"][:, :3], m.get("uv0", z)[:, :2], m.get("uv1", m.get("uv0", z))[:, :2], m.get("normal", np.zeros((n, 3), "f4"))[:, :3]]).astype("f4")
            p = self.progs[prog]; names = [("pos", 3), ("uv0", 2), ("uv1", 2), ("normal", 3)]
            fmt = " ".join(f"{c}f" if a in p else f"{c * 4}x" for a, c in names)
            self.vao[k, prog] = self.gl.vertex_array(p, [(self.gl.buffer(data.tobytes()), fmt, *[a for a, _ in names if a in p])], self.gl.buffer(m["index"].tobytes()))
        return self.vao[k, prog]
    def begin(self, background=(0, 0, 0, 0)):
        self.fbo.use(); self.fbo.clear(*background); self.gl.enable(moderngl.DEPTH_TEST)
    def draw(self, mesh, sub, place, kind, values, textures, blend=None, write=True):
        p = self.progs[kind]; vao = self.mesh(mesh, kind); g = self.gl
        p["place"].write(place.T.astype("f4").tobytes()); p["view"].write(self.view.T.astype("f4").tobytes())
        for n, v in values.items():
            if n in p: p[n].value = v
        for i, (n, t) in enumerate(textures.items()):
            if n in p: t.use(i); p[n].value = i
        first, count, _, _ = self.d["meshes"][mesh]["sub"][sub]
        if blend: g.enable(moderngl.BLEND); g.blend_func = blend
        else: g.disable(moderngl.BLEND)
        self.fbo.depth_mask = write
        vao.render(moderngl.TRIANGLES, count, first=first // self.d["meshes"][mesh]["wide"])
        self.fbo.depth_mask = True
    def image(self):
        self.gl.copy_framebuffer(self.flat, self.fbo); return np.frombuffer(self.flat.read(components=4), np.uint8).reshape(self.size[1], self.size[0], 4)[::-1]

DEFAULTS = {"_Color": (1.0, 1.0, 1.0, 1.0), "_SecondTint": (0.5, 0.5, 0.5, 0.0), "_SecondColor": (1.0, 1.0, 1.0, 1.0), "_BlendIntensity": 2.0, "dual": 0.0, "shine": 0.0}

def draw_card(p, prefab, changes, show=(), hide=(), force=(), off=()):
    """`changes`: (end of the path, material number) -> {"textures": {...}, "colors": {...}}."""
    d = p.d; jobs = []
    for path, node, m in shown(d["prefabs"][prefab]["tree"], show, hide):
        if "draw" not in node or not node.get("mesh") or node["mesh"] not in d["meshes"]: continue
        on = node["draw"]["on"]
        if any(path.endswith(s) for s in force): on = True
        if any(path.endswith(s) for s in off): on = False
        if not on: continue
        for i, mk in enumerate(node["draw"]["materials"]):
            if mk not in d["materials"] or i >= len(d["meshes"][node["mesh"]]["sub"]): continue
            mat = d["materials"][mk]; ch = next((c for (s, n), c in changes.items() if n == i and path.endswith(s)), {})
            kind = ch.get("kind") or KINDS.get(mat["shader"], "plain")
            values = dict(DEFAULTS); values.update({k: v for k, v in mat["floats"].items()}); values.update(mat["colors"]); values.update(ch.get("values", {}))
            tex = {}
            for n, (t, s, o) in mat["textures"].items():
                values[n + "_ST"] = (*s, *o)
                if t in d["textures"] and "image" in d["textures"][t]: tex[n] = p.texture(t)
            for n, t in ch.get("textures", {}).items(): tex[n] = p.texture(t) if isinstance(t, str) else t; values.setdefault(n + "_ST", (1.0, 1.0, 0.0, 0.0))
            for n, v in ch.get("st", {}).items(): values[n + "_ST"] = v
            if "_MainTex" not in tex: print("no texture", path, mat["name"], file=sys.stderr); continue
            queue = mat["queue"] if (mat["queue"] or -1) > 0 else {"multiply": 2999, "alpha": 3000}.get(kind, 2000)
            jobs.append((queue, m[1, 3], path, node["mesh"], i, m, kind, values, tex))
    jobs.sort(key=lambda j: j[:2])
    for q, _, path, mesh, i, m, kind, values, tex in jobs:
        blend = (moderngl.DST_COLOR, moderngl.ZERO) if kind == "multiply" else (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA, moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA) if kind == "alpha" else None
        p.draw(mesh, i, m, kind, values, tex, blend, blend is None)
    return jobs
