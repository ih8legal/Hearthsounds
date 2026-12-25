"""Scratch: draws diamond models."""
import numpy as np, moderngl
from dia import Dia, movement
from art_looks import EFFECTS, Material, look as make_look
from look_gl import numbers as look_numbers, source as look_source
VERT = """#version 330
in vec3 at; in vec2 a; in vec2 b; in vec2 d; in vec4 tint; out vec2 uv, uv2, uv3; out vec4 col; uniform vec4 view; uniform float flip;
void main(){ uv = a; uv2 = b; uv3 = d; col = tint; gl_Position = vec4(flip * (at.x - view.x) / view.z * 2., (at.z - view.y) / view.w * 2., -at.y / 16., 1.); }"""
HEAD = """#version 330
in vec2 uv, uv2, uv3; in vec4 col; out vec4 o; uniform float time;
uniform sampler2D MainTex, FXTex, DistortionTexture, MaskTexture, EffectTex; uniform vec4 MainTex_ST, FXTex_ST, DistortionTexture_ST, MaskTexture_ST, EffectTex_ST;
uniform vec4 Color, FXTint, EffectColor, EffectBlend, EffectTranslate, EffectRotate, EffectScale, EffectDistort, FlowMapTranslate, FlowMapScale; uniform sampler2D FlowMapTex; uniform float Intensity, FXIntensity, FXRotate, DistortionIntensity, MaskIntensity, FXUVSource, MaskUVSource, UseAlpha;
uniform vec2 MainTexScroll, MainTexScale, FXScroll, FXScale, DistortionScroll, DistortionScale, MaskScroll, MaskScale;
vec2 st(vec2 p, vec4 s){ return p * s.xy + s.zw; }
vec2 pick(float w){ return w > .5 ? uv2 : uv; }
vec2 rot(vec2 p, float a, vec2 c){ p -= c; return vec2(cos(a) * p.x + sin(a) * p.y, -sin(a) * p.x + cos(a) * p.y) + c; }
"""
PUSH = "vec2 push(sampler2D s, vec2 p, float k){ return (texture(s, p).rg - PUSHMID) * k * PUSHBY; }\n"
MAIN = "vec2 mainAt(){ return st(uv, MainTex_ST) * MainTexScale + MainTexScroll * time / 20.; }\n" + PUSH + """
vec2 around(vec2 p, vec4 size, vec4 turn, vec4 move){ p = (p - size.zw) * size.xy + size.zw; p = rot(p, turn.x + turn.y * time, turn.zw); return p + move.xy + move.zw * time / 20.; }
vec3 blend(vec3 b, vec4 e, vec4 how, float k){ vec3 c = how.w > 0. ? mix(b, e.rgb, clamp(e.a * how.w, 0., 1.)) : b; c += e.rgb * c * how.y + e.rgb * how.x;
 if (how.z > 0.) c = mix(b, mix(2. * c * e.rgb, 1. - 2. * (1. - c) * (1. - e.rgb), step(.5, c)), how.z); return mix(b, c, clamp(k, 0., 1.)); }
"""
DIST = "vec2 d = push(DistortionTexture, st(uv, DistortionTexture_ST) * DistortionScale + DistortionScroll * time / 20., DistortionIntensity);"
MASK = "vec4 m = texture(MaskTexture, st(pick(MaskUVSource), MaskTexture_ST) * MaskScale + MaskScroll * time / 20.);"
FLOW = """vec4 w = texture(FlowMapTex, uv); vec2 p = (w.xy - FlowMapScale.zw) * FlowMapScale.xy + FlowMapScale.zw + FlowMapTranslate.xy + FlowMapTranslate.zw * time / 20.; vec4 e = texture(EffectTex, around(p, EffectScale, EffectRotate, EffectTranslate)) * EffectColor;
 vec4 c = texture(MainTex, mainAt() + (e.xy - .5) * EffectDistort.xy * w.z) * Color; c.rgb = blend(c.rgb, e, EffectBlend, w.z);"""
FRAG = {
 "VAT/Unlit_Diffuse": "void main(){ o = vec4(texture(MainTex, st(uv, MainTex_ST)).rgb * Color.rgb, 1.); }",
 "VAT/Unlit_Diffuse_FadeTexture": "uniform float VAT_UVStart, MainTex_Blend; void main(){ float h = VAT_UVStart / 2.; vec2 p = uv * vec2(1., h); o = vec4(mix(texture(MainTex, p), texture(MainTex, p + vec2(0., h)), MainTex_Blend).rgb * Color.rgb, 1.); }",
 "VAT/Unlit_Transparent": "void main(){ o = texture(MainTex, st(uv, MainTex_ST)) * Color * Intensity; }",
 "VAT/Simple_Scroll": MAIN + "void main(){ o = texture(MainTex, mainAt()) * Color * Intensity; }",
 "VAT/Simple_Scroll_Masked": MAIN + "void main(){ o = texture(MainTex, mainAt()) * Color * Intensity; " + MASK + " o *= m.r; }",
 "VAT/Diffuse_Additive_Scroll": MAIN + "void main(){ vec4 c = texture(MainTex, mainAt()) * Color; vec2 p = rot(st(pick(FXUVSource), FXTex_ST) * FXScale, FXRotate, vec2(.5)) + FXScroll * time / 20.; o = vec4(c.rgb + texture(FXTex, p).rgb * FXTint.rgb * FXIntensity * c.a, 1.); }",
 "Hero/Diffuse/DiffuseAlphaMaskScroller": MAIN + "void main(){ vec4 c = texture(MainTex, mainAt()); vec2 p = st(uv, FXTex_ST) * FXScale + FXScroll * time / 20.; o = vec4(c.rgb * FXTint.rgb + texture(FXTex, p).rgb * Color.rgb * Intensity * c.a, 1.); }",
 "VAT/Distortion": MAIN + "void main(){ " + DIST + " o = texture(MainTex, mainAt() + d) * Color * Intensity; }",
 "VAT/Distortion_Masked": MAIN + "void main(){ " + DIST + " o = texture(MainTex, mainAt() + d) * Color * Intensity; " + MASK + " o *= m.r; }",
 "VAT/Distortion_MaskedDistortion": MAIN + "void main(){ " + MASK + DIST + " o = texture(MainTex, mainAt() + d * m.r * MaskIntensity) * Color * Intensity; }",
 "VAT/Diffuse_Effect": MAIN + "void main(){ vec4 e = texture(EffectTex, around(st(uv, EffectTex_ST), EffectScale, EffectRotate, EffectTranslate)) * EffectColor; vec4 c = texture(MainTex, mainAt() + (e.xy - .5) * EffectDistort.xy) * Color * Intensity; o = vec4(blend(c.rgb, e, EffectBlend, c.a), UseAlpha > .5 ? c.a : 1.); }",
 "VAT/Diffuse_Effect_Masked": MAIN + "void main(){ " + MASK + " vec4 e = texture(EffectTex, around(st(uv, EffectTex_ST), EffectScale, EffectRotate, EffectTranslate)) * EffectColor; vec4 c = texture(MainTex, mainAt() + (e.xy - .5) * EffectDistort.xy) * Color * Intensity; o = vec4(blend(c.rgb, e, EffectBlend, m.r * MaskIntensity), UseAlpha > .5 ? c.a : 1.); }",
 "VAT/Unlit_Diffuse_Flowmap": MAIN + "void main(){ " + FLOW + " o = vec4(c.rgb, 1.); }",
 "VAT/Unlit_Transparent_Flowmap": MAIN + "void main(){ " + FLOW + " o = c; }",
 "Hero/AlphaScroll_2Textures": MAIN + "void main(){ o = texture(MainTex, st(uv, MainTex_ST)) * Color * Intensity; o *= texture(FXTex, st(uv, FXTex_ST) * FXScale + FXScroll * time / 20.); }",
 "Hero/Multiply/MultiplyPS": "void main(){ o = texture(MainTex, st(uv, MainTex_ST)) * Color; }",
 "Hero/Additive/Additive": "void main(){ o = texture(MainTex, st(uv, MainTex_ST)) * Color; }",
 "Hero/Unlit/Unlit_Texture": "void main(){ o = vec4(texture(MainTex, st(uv, MainTex_ST)).rgb, 1.); }",
 "Hero/Unlit/Unlit_TransparentColor": "void main(){ o = texture(MainTex, st(uv, MainTex_ST)) * Color; }",
 "*": "void main(){ o = texture(MainTex, st(uv, MainTex_ST)) * vec4(Color.rgb, 1.); o.a = 1.; }",
 "VAT/Depth_Mask": "void main(){ o = vec4(0.); }",
}
FRAG["Hero/AlphaDistortion/AlphaDistortion"] = FRAG["Hero/TransparentDistortion"] = FRAG["VAT/Distortion"]; FRAG["Hero/AlphaDistortion/AlphaDistortion_WithMask"] = FRAG["VAT/Distortion_Masked"]; FRAG["Hero/AlphaDistortion/AlphaDistortion_MaskedDistortion"] = FRAG["VAT/Distortion_MaskedDistortion"]
FRAG["FX/CommonFX"] = """uniform float TextureType, ColorMul, ColorAdd, AlphaMul, Coloring, MiddlePointPos, Scrolling, SwapUV, SecondTexture, SecondTextureType, ColorMul2, SecondTexRotation, SecondTexRotSpeed, SecondTexInitRot, SecondTexSwapUV, Dissolve, DissolveFactor, DissolveSmoothness, MinAlpha, VertexMask, VertexMaskAlphaMul;
uniform vec4 WhiteColor, MidColor, LastColor, ScrollingSpeed, Color2, SecondTexSpeed_NoiseForce, VertexMaskUVScaleOffset, VertexMaskLinearGradient, SecondTex_ST; uniform sampler2D SecondTex;
vec4 kind(vec4 t, float k){ if (k < .5) return t; if (k < 1.5) return vec4(t.rgb, t.r); if (k < 2.5) return vec4(t.a); return vec4(vec3(dot(t.rgb, vec3(.299, .587, .114))), dot(t.rgb, vec3(.299, .587, .114))); }
void main(){ vec2 a = SwapUV > .5 ? uv.yx : uv; a = st(a, MainTex_ST); if (Scrolling > .5) a += ScrollingSpeed.xy * time; vec2 b = SecondTexSwapUV > .5 ? uv.yx : uv; b = st(b, SecondTex_ST);
 if (SecondTexRotation > .5) b = rot(b, SecondTexInitRot + SecondTexRotSpeed * time, vec2(.5)); b += SecondTexSpeed_NoiseForce.xy * time; vec4 s = texture(SecondTex, b);
 if (SecondTexture > .5 && SecondTexture < 1.5) a += (s.rg - .5) * SecondTexSpeed_NoiseForce.zw; s = kind(s, SecondTextureType) * vec4(Color2.rgb * ColorMul2, Color2.a);
 vec4 t = kind(texture(MainTex, a), TextureType); if (SecondTexture > 1.5 && SecondTexture < 2.5) t += s; else if (SecondTexture > 2.5 && SecondTexture < 3.5) t *= s;
 if (Coloring > .5 && Coloring < 1.5) { float v = t.r; t.rgb = v < MiddlePointPos ? mix(LastColor.rgb, MidColor.rgb, v / max(MiddlePointPos, .001)) : mix(MidColor.rgb, WhiteColor.rgb, (v - MiddlePointPos) / max(1. - MiddlePointPos, .001)); }
 float alpha = t.a * Color.a * col.a; if (Dissolve > .5) { float k = Dissolve < 1.5 ? t.a : s.a; alpha *= smoothstep(DissolveFactor, DissolveFactor + DissolveSmoothness + .001, k); }
 if (VertexMask > .5) { vec2 q = uv * VertexMaskUVScaleOffset.xy + VertexMaskUVScaleOffset.zw; vec4 g = VertexMaskLinearGradient; alpha *= 1.; }
 alpha *= AlphaMul; vec3 c = (t.rgb * Color.rgb * col.rgb * ColorMul + ColorAdd) * alpha; o = vec4(c, clamp(alpha, 0., 1.)); }"""
BLEND = {0: moderngl.ZERO, 1: moderngl.ONE, 2: moderngl.DST_COLOR, 3: moderngl.SRC_COLOR, 4: moderngl.ONE_MINUS_DST_COLOR, 5: moderngl.SRC_ALPHA, 6: moderngl.ONE_MINUS_SRC_COLOR, 7: moderngl.DST_ALPHA, 8: moderngl.ONE_MINUS_DST_ALPHA, 9: 0x0308, 10: moderngl.ONE_MINUS_SRC_ALPHA}
QUEUE = {"Background": 1000, "Geometry": 2000, "AlphaTest": 2450, "Transparent": 3000, "Overlay": 4000}
class Painter:
    def __init__(self, D, size=512, gl=None):
        self.D, self.size = D, size; self.gl = gl or moderngl.create_standalone_context(backend="egl"); self.programs, self.textures = {}, {}; self.mid, self.by, self.looks, self.unknown = "0.5", "0.01", {}, set()
        self.color = self.gl.texture((size, size), 4, samples=0); self.fbo = self.gl.framebuffer([self.color], self.gl.depth_renderbuffer((size, size))); self.white = self.gl.texture((1, 1), 4, b"\xff" * 4); self.grey = self.gl.texture((1, 1), 4, b"\x80\x80\x80\xff"); self.black = self.gl.texture((1, 1), 4, b"\0\0\0\0")
    def program(self, name):
        key = name if name in FRAG else "*"
        if key == "*" and name not in self.unknown: self.unknown.add(name); print("UNKNOWN PAINT", name)
        k = (key, self.mid, self.by)
        if k not in self.programs: self.programs[k] = self.gl.program(vertex_shader=VERT, fragment_shader=HEAD + FRAG[key].replace("PUSHMID", self.mid).replace("PUSHBY", self.by))
        return self.programs[k]
    def look(self, q):
        """the golden art's program and numbers for a material"""
        if q["thing"] not in self.looks:
            tree = self.D.parts.tree(q["thing"]); m = Material(tree, None, EFFECTS); numbers = []; own = {}
            def texture(ref):
                r = self.D.parts.follow(q["thing"][0], {"m_FileID": ref[0], "m_PathID": ref[1]}) if ref else None
                if r is None: return None
                if r not in own: own[r] = len(numbers); numbers.append(r)
                return own[r]
            l = make_look(m, texture, None); alpha = q["shader"]["name"].endswith("Alpha"); self.looks[q["thing"]] = (l, numbers, self.gl.program(vertex_shader=VERT, fragment_shader="#version 330\n" + look_source(l, alpha)) if l else None)
        return self.looks[q["thing"]]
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
    def draw(self, things, time=0., clear=(0, 0, 0, 0), view=(-.005, .11, 2.575, 2.575), flip=1., keep=lambda t: True, line=None, cull=True):
        g = self.gl; self.fbo.use(); g.viewport = (0, 0, self.size, self.size); self.fbo.color_mask = (True,) * 4; self.fbo.depth_mask = True; self.fbo.clear(*clear, depth=1.); g.enable(g.DEPTH_TEST); g.depth_func = "<="; g.front_face = "cw"
        for t in things:
            if not keep(t): continue
            m, n, q = t["mesh"], t["node"], t["mat"]; pos = m["pos"]; now = line.at(n["name"], t["sub"], time) if line else {}
            if t["move"] is not None:
                va = n["va"]; O, R = va["OriginalFrameCount"], len(t["move"]); step = max(round(O / R), 1); p = time * va["OriginalFPS"] * va["AnimationSpeed"] % O / step; i = min(int(p), R - 1); f = p - i if i < R - 1 else min((p - i) * step / max(O - i * step, 1), 1); pos = pos + t["move"][i] * (1 - f) + t["move"][(i + 1) % R] * f
            w = (n["m"] @ np.c_[pos, np.ones(m["n"])].T).T[:, :3].astype("f4"); data = np.hstack([w, m["uv"], m["uv2"], m["uv3"], m["col"]]).astype("f4"); s = q["shader"]; golden = s["name"].startswith("Custom/Card/GoldenPortraitUber"); d = s["defaults"]
            def fl(k, z=0.):
                if k in now and np.ndim(now[k]) == 0: return float(now[k])
                return q["f"].get(k, (d.get(k) or (0, [z]))[1][0] if d.get(k) and d[k][1] else z)
            def ve(k): return now[k] if k in now and np.ndim(now[k]) else q["c"].get(k, (d.get(k) or (0, [1, 1, 1, 1]))[1])
            if golden:
                l, numbers, p = self.look(q)
                if not p: continue
                P, F, C = look_numbers(l, time); main = q["tex"].get("_MainTex"); u = {"part": tuple(main[1] + main[2]) if main else (1, 1, 0, 0)}
                for k, x in (("place", P), ("flowPlace", F), ("color", C)):
                    if k in p: p[k].write(x.astype("f4").tobytes()[:p[k].array_length * x.shape[1] * 4])
                if "part" in p: p["part"].value = u["part"]
                names = [("picture", l["main"]), ("mask", l.get("mask"))] + [(f"texture{i}", e.get("texture")) for i, e in enumerate(l.get("effects", []))] + [(f"flow{i}", e.get("flow")) for i, e in enumerate(l.get("effects", []))]
                for i, (k, x) in enumerate([z for z in names if z[1] is not None and z[0] in p]): self.texture(numbers[x]).use(i); p[k].value = i
            else:
                p = self.program(s["name"])
                def put(name, value):
                    if name in p: p[name].value = tuple(map(float, value))[:p[name].dimension] if np.ndim(value) else float(value)
                for k in ("Color", "FXTint", "EffectColor", "EffectBlend", "EffectTranslate", "EffectRotate", "EffectScale", "EffectDistort", "FlowMapTranslate", "FlowMapScale", "WhiteColor", "MidColor", "LastColor", "ScrollingSpeed", "Color2", "SecondTexSpeed_NoiseForce", "VertexMaskUVScaleOffset", "VertexMaskLinearGradient"): put(k, ve("_" + k))
                for k in ("Intensity", "FXIntensity", "FXRotate", "DistortionIntensity", "MaskIntensity", "FXUVSource", "MaskUVSource", "UseAlpha", "VAT_UVStart", "MainTex_Blend", *"TextureType ColorMul ColorAdd AlphaMul Coloring MiddlePointPos Scrolling SwapUV SecondTexture SecondTextureType ColorMul2 SecondTexRotation SecondTexRotSpeed SecondTexInitRot SecondTexSwapUV Dissolve DissolveFactor DissolveSmoothness MinAlpha VertexMask VertexMaskAlphaMul".split()): put(k, fl("_" + k, 1. if "ntensity" in k else 0.))
                for k in ("MainTex", "FX", "Distortion", "Mask"): put(k + "Scroll", (fl(f"_{k}ScrollX"), fl(f"_{k}ScrollY"))); put(k + "Scale", (fl(f"_{k}ScaleX", 1.), fl(f"_{k}ScaleY", 1.)))
                alias = {}
                if s["name"].endswith("Simple_Scroll"): put("MainTexScroll", (fl("_ScrollX"), fl("_ScrollY"))); put("MainTexScale", (1, 1))
                if s["name"] in ("Hero/TransparentDistortion", "Hero/AlphaDistortion/AlphaDistortion_MaskedDistortion"): alias = {"DistortionTexture": "_FxTex", "MaskTexture": "_MaskTex"}; put("MainTexScroll", (fl("_ScrollX"), fl("_ScrollY"))); put("MainTexScale", (fl("_ScaleX", 1.), fl("_ScaleY", 1.))); put("DistortionIntensity", fl("_FxIntensity", 1.)); put("DistortionScroll", (fl("_FxScrollX"), fl("_FxScrollY"))); put("DistortionScale", (fl("_FxScaleX", 1.), fl("_FxScaleY", 1.)))
                if s["name"] == "Hero/AlphaScroll_2Textures": alias = {"FXTex": "_FxTex"}; put("FXScroll", (fl("_ScrollX"), fl("_ScrollY"))); put("FXScale", (fl("_ScaleX", 1.), fl("_ScaleY", 1.)))
                if s["name"] == "Hero/Diffuse/DiffuseAlphaMaskScroller": alias = {"FXTex": "_ScrollingTex"}; put("FXScroll", (20 * fl("_XSpeed"), 20 * fl("_YSpeed"))); put("FXScale", (fl("_ScaleX", 1.), fl("_ScaleY", 1.))); put("Color", ve("_TintColor")); put("FXTint", ve("_tint"))
                for i, k in enumerate(("MainTex", "FXTex", "DistortionTexture", "MaskTexture", "EffectTex", "FlowMapTex", "SecondTex")):
                    if k in p:
                        x = q["tex"].get(alias.get(k, "_" + k)); none = (d.get(alias.get(k, "_" + k)) or (0, 0, "white"))[2]; (self.texture(x[0]) if x else (self.grey if k == "DistortionTexture" else self.black if none in ("black", "clear") else self.white)).use(i); p[k].value = i
                        if k + "_ST" in p: p[k + "_ST"].value = tuple(now[f"_{k}_ST"]) if f"_{k}_ST" in now else tuple(x[1] + x[2]) if x else (1, 1, 0, 0)
                put("time", time)
            p["view"].value = view; p["flip"].value = flip; s = s["passes"][-1 if s["name"] == "FX/CommonFX" else 0]; b = s["blend"]; num = lambda v: fl(v) if isinstance(v, str) else v
            src, dst = int(num(b[0])), int(num(b[1])); on = (src, dst) != (1, 0); (g.enable if on else g.disable)(g.BLEND); g.blend_func = (BLEND[src], BLEND[dst], BLEND[int(num(b[2]))], BLEND[int(num(b[3]))])
            c = int(num(s["cull"])) if cull else 0; (g.enable if c else g.disable)(g.CULL_FACE); g.cull_face = "front" if c == 1 else "back"; self.fbo.depth_mask = bool(num(s["zwrite"])); self.fbo.color_mask = (False,) * 4 if q["shader"]["name"] == "VAT/Depth_Mask" else (True,) * 4
            vbo, ibo = g.buffer(data.tobytes()), g.buffer(m["subs"][t["sub"]].astype("u4").tobytes()); names = [("3f", "at"), ("2f", "a"), ("2f", "b"), ("2f", "d"), ("4f", "tint")]
            fmt = " ".join(a if b_ in p else {"3f": "12x", "2f": "8x", "4f": "16x"}[a] for a, b_ in names); vao = g.vertex_array(p, [(vbo, fmt, *[b_ for _, b_ in names if b_ in p])], ibo); vao.render(); vao.release(); vbo.release(); ibo.release()
        self.fbo.color_mask = (True,) * 4; self.fbo.depth_mask = True; g.disable(g.CULL_FACE); g.front_face = "ccw"; return np.frombuffer(self.color.read(), np.uint8).reshape(self.size, self.size, 4)[::-1]
