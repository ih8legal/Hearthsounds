"""Scratch: draws diamond models."""
import numpy as np, moderngl
from dia import Dia, movement
VERT = """#version 330
in vec3 at; in vec2 a; in vec2 b; in vec2 d; in vec4 tint; out vec2 uv, uv2, uv3; out vec4 col; uniform vec4 view; uniform float flip;
void main(){ uv = a; uv2 = b; uv3 = d; col = tint; gl_Position = vec4(flip * (at.x - view.x) / view.z * 2., (at.z - view.y) / view.w * 2., -at.y / 16., 1.); }"""
HEAD = """#version 330
in vec2 uv, uv2, uv3; in vec4 col; out vec4 o; uniform float time;
uniform sampler2D MainTex, FXTex, DistortionTexture, MaskTexture, EffectTex; uniform vec4 MainTex_ST, FXTex_ST, DistortionTexture_ST, MaskTexture_ST, EffectTex_ST;
uniform vec4 Color, FXTint, EffectColor, EffectBlend, EffectTranslate, EffectRotate, EffectScale, EffectDistort; uniform float Intensity, FXIntensity, FXRotate, DistortionIntensity, MaskIntensity, FXUVSource, MaskUVSource, UseAlpha;
uniform vec2 MainTexScroll, MainTexScale, FXScroll, FXScale, DistortionScroll, DistortionScale, MaskScroll, MaskScale;
vec2 st(vec2 p, vec4 s){ return p * s.xy + s.zw; }
vec2 pick(float w){ return w > .5 ? uv2 : uv; }
vec2 rot(vec2 p, float a, vec2 c){ p -= c; return vec2(cos(a) * p.x + sin(a) * p.y, -sin(a) * p.x + cos(a) * p.y) + c; }
"""
MAIN = "vec2 mainAt(){ return st(uv, MainTex_ST) * MainTexScale + MainTexScroll * time / 20.; }\n"
FRAG = {
 "VAT/Unlit_Diffuse": "void main(){ o = vec4(texture(MainTex, st(uv, MainTex_ST)).rgb * Color.rgb, 1.); }",
 "VAT/Unlit_Transparent": "void main(){ o = texture(MainTex, st(uv, MainTex_ST)) * Color; o.rgb *= Intensity; }",
 "VAT/Simple_Scroll": MAIN + "void main(){ o = texture(MainTex, mainAt()) * Color; o.rgb *= Intensity; }",
 "VAT/Diffuse_Additive_Scroll": MAIN + "void main(){ vec4 c = texture(MainTex, mainAt()) * Color; vec2 p = rot(st(pick(FXUVSource), FXTex_ST) * FXScale, FXRotate, vec2(.5)) + FXScroll * time / 20.; o = vec4(c.rgb + texture(FXTex, p).rgb * FXTint.rgb * FXIntensity * FXMASK, 1.); }",
 "VAT/Distortion": MAIN + "void main(){ vec2 d = texture(DistortionTexture, st(uv, DistortionTexture_ST) * DistortionScale + DistortionScroll * time / 20.).rg - .5; o = texture(MainTex, mainAt() + d * DistortionIntensity * .1) * Color; o.rgb *= Intensity; }",
 "VAT/Distortion_Masked": MAIN + "void main(){ vec2 d = texture(DistortionTexture, st(uv, DistortionTexture_ST) * DistortionScale + DistortionScroll * time / 20.).rg - .5; o = texture(MainTex, mainAt() + d * DistortionIntensity * .1) * Color; o.rgb *= Intensity; vec4 m = texture(MaskTexture, st(pick(MaskUVSource), MaskTexture_ST) * MaskScale + MaskScroll * time / 20.); o *= m.r; }",
 "VAT/Distortion_MaskedDistortion": MAIN + "void main(){ vec4 m = texture(MaskTexture, st(pick(MaskUVSource), MaskTexture_ST) * MaskScale + MaskScroll * time / 20.); vec2 d = texture(DistortionTexture, st(uv, DistortionTexture_ST) * DistortionScale + DistortionScroll * time / 20.).rg - .5; o = texture(MainTex, mainAt() + d * DistortionIntensity * .1 * m.r * MaskIntensity) * Color; o.rgb *= Intensity; }",
 "VAT/Diffuse_Effect_Masked": MAIN + """void main(){ vec4 c = texture(MainTex, mainAt()) * Color; c.rgb *= Intensity; vec4 m = texture(MaskTexture, st(pick(MaskUVSource), MaskTexture_ST) * MaskScale + MaskScroll * time / 20.) * MaskIntensity;
 vec2 p = (st(uv, EffectTex_ST) - EffectScale.zw) * EffectScale.xy + EffectScale.zw; p = rot(p, EffectRotate.x + EffectRotate.y * time, EffectRotate.zw) + EffectTranslate.xy + EffectTranslate.zw * time / 20.;
 vec4 e = texture(EffectTex, p) * EffectColor; vec3 b = c.rgb; float k = clamp(m.r, 0., 1.); vec3 over = mix(2. * b * e.rgb, 1. - 2. * (1. - b) * (1. - e.rgb), step(.5, b));
 vec3 r = b; r += k * (EffectBlend.x * e.rgb + EffectBlend.y * b * e.rgb); r = mix(r, over, k * EffectBlend.z); r = mix(r, e.rgb, k * EffectBlend.w * e.a); o = vec4(r, UseAlpha > .5 ? c.a : 1.); }""",
 "*": "void main(){ o = texture(MainTex, st(uv, MainTex_ST)) * vec4(Color.rgb, 1.); o.a = 1.; }",
 "VAT/Depth_Mask": "void main(){ o = vec4(0.); }",
}
BLEND = {0: moderngl.ZERO, 1: moderngl.ONE, 2: moderngl.DST_COLOR, 3: moderngl.SRC_COLOR, 4: moderngl.ONE_MINUS_DST_COLOR, 5: moderngl.SRC_ALPHA, 6: moderngl.ONE_MINUS_SRC_COLOR, 7: moderngl.DST_ALPHA, 8: moderngl.ONE_MINUS_DST_ALPHA, 9: moderngl.SRC_ALPHA_SATURATE, 10: moderngl.ONE_MINUS_SRC_ALPHA}
QUEUE = {"Background": 1000, "Geometry": 2000, "AlphaTest": 2450, "Transparent": 3000, "Overlay": 4000}
class Painter:
    def __init__(self, D, size=512):
        self.D, self.size = D, size; self.gl = moderngl.create_standalone_context(backend="egl"); self.programs, self.textures = {}, {}; self.fxmask = "c.a"
        self.color = self.gl.texture((size, size), 4, samples=0); self.fbo = self.gl.framebuffer([self.color], self.gl.depth_renderbuffer((size, size))); self.white = self.gl.texture((1, 1), 4, b"\xff" * 4); self.grey = self.gl.texture((1, 1), 4, b"\x80\x80\x80\xff"); self.black = self.gl.texture((1, 1), 4, b"\0\0\0\0")
    def program(self, name):
        key = name if name in FRAG else "*"
        if (key, self.fxmask) not in self.programs: self.programs[key, self.fxmask] = self.gl.program(vertex_shader=VERT, fragment_shader=HEAD + FRAG[key].replace("FXMASK", self.fxmask))
        return self.programs[key, self.fxmask]
    def texture(self, thing):
        if thing not in self.textures:
            t = self.D.tex(thing); x = self.gl.texture(t["size"], 4, t["image"][::-1].tobytes()); x.repeat_x, x.repeat_y = t["wrap"][0] == 0, t["wrap"][1] == 0
            if t["filter"]: x.build_mipmaps(); x.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); x.anisotropy = 4
            else: x.filter = (moderngl.NEAREST, moderngl.NEAREST)
            self.textures[thing] = x
        return self.textures[thing]
    def queue(self, q):
        if q["queue"] > 0: return q["queue"]
        tags = q["shader"]["tags"]; tags = dict(tags["tags"] if isinstance(tags, dict) else tags) if tags else {}; k = tags.get("QUEUE", tags.get("Queue", "Geometry")); base, _, more = k.partition("+"); minus = base.partition("-"); return QUEUE.get(minus[0], 2000) + int(more or 0) - int(minus[2] or 0)
    def things(self, nodes):
        out = []
        for i, n in enumerate(nodes):
            if not (n["on"] and n.get("draw") and n.get("mesh")): continue
            m = self.D.mesh(n["mesh"]); mv = movement(n["va"], self.D.tex(self.D.parts.follow(n["file"], n["va"]["AnimationTexture"])), m) if n.get("va") else None
            for k, x in enumerate(n["mats"]):
                q = self.D.mat(x)
                if q and k < len(m["subs"]): out.append({"node": n, "mesh": m, "sub": k, "mat": q, "move": mv, "queue": self.queue(q), "at": (i, k)})
        return sorted(out, key=lambda t: (t["queue"], t["node"].get("order") or 0, t["at"]))
    def draw(self, things, time=0., clear=(0, 0, 0, 0), view=(-.005, .11, 2.575, 2.575), flip=1., keep=lambda t: True):
        self.fbo.use(); self.gl.viewport = (0, 0, self.size, self.size); self.fbo.clear(*clear, depth=1.); g = self.gl; g.enable(g.DEPTH_TEST); g.depth_func = "<="
        for t in things:
            if not keep(t): continue
            m, n, q = t["mesh"], t["node"], t["mat"]; pos = m["pos"]
            if t["move"] is not None: va = n["va"]; F = len(t["move"]); f = int(time * va["OriginalFPS"] * va["AnimationSpeed"] / max(va["OriginalFrameCount"] / F, 1)) % F; pos = pos + t["move"][f]
            w = (n["m"] @ np.c_[pos, np.ones(m["n"])].T).T[:, :3].astype("f4"); data = np.hstack([w, m["uv"], m["uv2"], m["uv3"], m["col"]]).astype("f4"); p = self.program(q["shader"]["name"]); d = q["shader"]["defaults"]
            def put(name, value):
                if name in p: p[name].value = tuple(value) if np.ndim(value) else float(value)
            fl = lambda k, z=0.: q["f"].get(k, (d.get(k) or (0, [z]))[1][0] if d.get(k) and d[k][1] else z)
            for k in ("Color", "FXTint", "EffectColor", "EffectBlend", "EffectTranslate", "EffectRotate", "EffectScale", "EffectDistort"): put(k, q["c"].get("_" + k, (d.get("_" + k) or (0, [1, 1, 1, 1]))[1]))
            for k in ("Intensity", "FXIntensity", "FXRotate", "DistortionIntensity", "MaskIntensity", "FXUVSource", "MaskUVSource", "UseAlpha"): put(k, fl("_" + k, 1. if "ntensity" in k else 0.))
            for k in ("MainTex", "FX", "Distortion", "Mask"): put(k + "Scroll", (fl(f"_{k}ScrollX"), fl(f"_{k}ScrollY"))); put(k + "Scale", (fl(f"_{k}ScaleX", 1.), fl(f"_{k}ScaleY", 1.)))
            if q["shader"]["name"].endswith("Simple_Scroll"): put("MainTexScroll", (fl("_ScrollX"), fl("_ScrollY"))); put("MainTexScale", (1, 1))
            for i, k in enumerate(("MainTex", "FXTex", "DistortionTexture", "MaskTexture", "EffectTex")):
                if k in p:
                    x = q["tex"].get("_" + k); (self.texture(x[0]) if x else (self.grey if k == "DistortionTexture" else self.white)).use(i); p[k].value = i
                    if k + "_ST" in p: p[k + "_ST"].value = tuple(x[1] + x[2]) if x else (1, 1, 0, 0)
            put("view", view); put("flip", flip); put("time", time); s = q["shader"]["passes"][0]; b = s["blend"]; num = lambda v: (q["f"].get(v, fl(v)) if isinstance(v, str) else v)
            src, dst = int(num(b[0])), int(num(b[1])); on = (src, dst) != (1, 0); (g.enable if on else g.disable)(g.BLEND); g.blend_func = (BLEND[src], BLEND[dst], BLEND[int(num(b[2]))], BLEND[int(num(b[3]))])
            cull = int(num(s["cull"])); g.disable(g.CULL_FACE); self.fbo.depth_mask = bool(num(s["zwrite"])); self.fbo.color_mask = (False,) * 4 if q["shader"]["name"] == "VAT/Depth_Mask" else (True,) * 4
            vbo, ibo = g.buffer(data.tobytes()), g.buffer(m["subs"][t["sub"]].astype("u4").tobytes()); names = [("3f", "at"), ("2f", "a"), ("2f", "b"), ("2f", "d"), ("4f", "tint")]
            fmt = " ".join(a if b_ in p else a.replace("f", "x4") if False else (a if b_ in p else {"3f": "12x", "2f": "8x", "4f": "16x"}[a]) for a, b_ in names); vao = g.vertex_array(p, [(vbo, fmt, *[b_ for _, b_ in names if b_ in p])], ibo); vao.render(); vao.release(); vbo.release(); ibo.release()
        self.fbo.color_mask = (True,) * 4; self.fbo.depth_mask = True; return np.frombuffer(self.color.read(), np.uint8).reshape(self.size, self.size, 4)[::-1]
