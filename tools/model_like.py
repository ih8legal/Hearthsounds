"""Scratch: draws the models from diamonds.json and Blizzard's server alone, the way the app will."""
import json, math, pathlib
import moderngl, numpy as np
from app_like import CACHE, dxt, Painter as Cards
from look_gl import A, numbers as look_numbers
import look_gl
VERT = """#version 300 es
precision highp float;
precision highp int;
uniform vec4 place0, place1, place2, view;
uniform sampler2D recording;
uniform ivec4 tape;
uniform ivec2 frames;
uniform float between;
in vec3 at; in vec2 uv; in vec2 uv2; in vec4 tint; in float number;
out vec2 a, b; out vec4 colors;
vec4 read(int i, int row) { return texelFetch(recording, ivec2(i % tape.y, tape.z - 1 - row - i / tape.y), 0); }
vec3 moved(int frame) {
  int i = frame * tape.x + clamp(int(number * float(tape.x)), 0, tape.x - 1);
  vec4 first = read(i, 0), second = read(i, tape.w);
  vec3 off = vec3(first.x + first.y / 255.0, second.x + second.y / 255.0, first.z + first.w / 255.0) - 0.5;
  float range = floor((second.z + second.w / 255.0) * 255.0 + 0.5);
  return off * vec3(-1.0, 1.0, 1.0) * (range - 1.0) * 0.02;
}
void main() {
  vec3 here = at;
  if (tape.x > 0) here += mix(moved(frames.x), moved(frames.y), between);
  vec4 p = vec4(here, 1.0);
  a = uv; b = uv2; colors = tint;
  gl_Position = vec4(dot(place0, p) * view.x + view.y, dot(place2, p) * view.z + view.w, -dot(place1, p) / 16.0, 1.0);
}
"""
PAINT = """vec3 paint(vec3 base, vec4 e, vec4 how, float share) {
  vec3 c = how.w > 0.0 ? mix(base, e.rgb, clamp(e.a * how.w, 0.0, 1.0)) : base;
  c += e.rgb * c * how.y + e.rgb * how.x;
  if (how.z > 0.0) c = mix(base, mix(2.0 * c * e.rgb, 1.0 - 2.0 * (1.0 - c) * (1.0 - e.rgb), step(0.5, c)), how.z);
  return mix(base, c, clamp(share, 0.0, 1.0));
}
"""
KINDS = {1: "vec4({0}.rgb, {0}.r)", 2: "vec4({0}.a)", 3: "vec4(dot({0}.rgb, vec3(0.299, 0.587, 0.114)))"}
def steps(p):
    """name -> the texture step"""
    out = {k: p[k] for k in ("main", "push", "with", "effect", "glow", "mask") if k in p}
    if "mask" in p.get("push", {}): out["pushMask"] = p["push"]["mask"]
    return out
def fragment(p):
    S = steps(p); o = ["#version 300 es", "precision highp float;", "in vec2 a, b; in vec4 colors; out vec4 o;"]
    for k in S: o.append(f"uniform sampler2D {k}T; uniform vec3 {k}X, {k}Y;")
    if "flow" in p.get("effect", {}): o.append("uniform sampler2D flowT; uniform vec3 flowX, flowY;")
    o.append("uniform vec4 color, effectColor, effectHow, withColor; uniform vec3 glowColor, dark, middle, light; uniform vec2 effectPush, withBy, fade, dissolve; uniform float pushBy, pushMaskBy, effectBy, rampAt, more;")
    o.append("vec2 spot(vec2 p, vec3 x, vec3 y) { return vec2(dot(x, vec3(p, 1.0)), dot(y, vec3(p, 1.0))); }")
    if "effect" in p: o.append(PAINT)
    def at(k): s = S[k]; v = "b" if s.get("second") else "a"; return f"spot({v}{'.yx' if s.get('swap') else ''}, {k}X, {k}Y)"
    def tex(k, where=None): t = f"texture({k}T, {where or at(k)})"; return t
    o.append("void main() {"); o.append(f"  vec2 p = {at('main')};")
    if "push" in p:
        o.append(f"  vec2 d = ({tex('push')}.rg - 0.5) * pushBy;")
        if "pushMask" in S: o.append(f"  d *= {tex('pushMask')}.r * pushMaskBy;")
        o.append("  p += d;")
    w = p.get("with")
    if w and "by" in w: o.append(f"  p += ({tex('with')}.rg - 0.5) * withBy;")
    e = p.get("effect")
    if e:
        if "flow" in e: o.append("  vec4 w = texture(flowT, a);\n  vec4 e = texture(effectT, spot(spot(w.xy, flowX, flowY), effectX, effectY)) * effectColor;\n  p += (e.xy - 0.5) * effectPush * w.z;")
        else: o.append(f"  vec4 e = {tex('effect')} * effectColor;\n  p += (e.xy - 0.5) * effectPush;")
    if "fade" in p: o.append("  p.y *= fade.x;\n  vec4 t = mix(texture(mainT, p), texture(mainT, p + vec2(0.0, fade.x)), fade.y);")
    else: o.append("  vec4 t = texture(mainT, p);")
    k = p["main"].get("kind")
    if k: o.append(f"  t = {KINDS[k].format('t')};")
    if w and "by" not in w:
        o.append(f"  vec4 s = {tex('with')};")
        if w.get("kind"): o.append(f"  s = {KINDS[w['kind']].format('s')};")
        o.append("  s *= withColor;"); o.append("  t += s;" if w.get("adds") else "  t *= s;")
    if "ramp" in p: o.append("  float v = t.r;\n  t.rgb = v < rampAt ? mix(dark, middle, v / max(rampAt, 0.001)) : mix(middle, light, (v - rampAt) / max(1.0 - rampAt, 0.001));")
    if "dissolve" in p: o.append(f"  float k = {'s.a' if p.get('dissolvesWithSecond') else 't.a'};")
    if "color" in p: o.append("  t *= color;")
    if p.get("points"): o.append("  t *= colors;")
    if "glow" in p: o.append(f"  t.rgb += {tex('glow')}.rgb * glowColor * t.a;")
    if e:
        share = "w.z" if "flow" in e else f"{tex('mask')}.r * effectBy" if e.get("share") == "mask" else "t.a"
        o.append(f"  t.rgb = paint(t.rgb, e, effectHow, {share});")
    if "mask" in p and (not e or e.get("share") != "mask"): o.append(f"  t{'.a' if p['mask'].get('fades') else ''} *= {tex('mask')}{'' if p['mask'].get('whole') and not p['mask'].get('fades') else '.a' if p['mask'].get('whole') else '.r'};")
    if "dissolve" in p: o.append("  t.a *= smoothstep(dissolve.x, dissolve.x + dissolve.y, k);")
    if p.get("ready"): o.append("  t.rgb = (t.rgb + more) * t.a;")
    if p.get("darkens"): o.append("  t.rgb = mix(vec3(1.0), t.rgb, t.a);")
    if p.get("solid"): o.append("  t.a = 1.0;")
    o.append("  o = t;\n}"); return "\n".join(o)
def now(x, t):
    """numbers at a time: a list, or moments"""
    if not (x and isinstance(x[0], list)): return x
    if t <= x[0][0]: return x[0][1:]
    for a, b in zip(x, x[1:]):
        if t < b[0]: k = (t - a[0]) / ((b[0] - a[0]) or 1); return [p + (q - p) * k for p, q in zip(a[1:], b[1:])]
    return x[-1][1:]
def affine(s, t, sec):
    w, h, r, u = now(s["part"], t); m = A([[w, 0, r], [0, h, u], [0, 0, 1]]); turn = now(s.get("turn", [0, 0]), t); roll = now(s.get("roll", [0, 0]), t)
    return m.then(A.turn(turn[0] + turn[1] * sec, .5, .5)).then(A.move(roll[0] * sec, roll[1] * sec))
def effect_affine(s, t, sec):
    m = A.move(0, 0) if "flow" in s else affine({"part": s["part"]}, t, sec); w, h, x, y = now(s["size"], t); an, av, cx, cy = now(s["turn"], t); mx, my, vx, vy = now(s["move"], t)
    return m.then(A.size(w, h, x, y)).then(A.turn(an + av * sec, cx, cy)).then(A.move(mx + vx * sec, my + vy * sec))
def flow_affine(s, t, sec): w, h, x, y = now(s["flowSize"], t); mx, my, vx, vy = now(s["flowMove"], t); return A.size(w, h, x, y).then(A.move(mx + vx * sec, my + vy * sec))
BLEND = [moderngl.ZERO, moderngl.ONE, moderngl.DST_COLOR, moderngl.SRC_COLOR, moderngl.ONE_MINUS_DST_COLOR, moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_COLOR, moderngl.DST_ALPHA, moderngl.ONE_MINUS_DST_ALPHA, 0x0308, moderngl.ONE_MINUS_SRC_ALPHA]
class Show(Cards):
    def __init__(self, path, gl, size=1024, samples=4):
        self.d = json.loads(pathlib.Path(path).read_text()); self.gl = gl; self.tex, self.vao, self.blobs, self.programs = {}, {}, {}, {}; self.loaded = 0; self.size = size
        self.fbo = gl.framebuffer([gl.renderbuffer((size, size), 4, samples=samples)], gl.depth_renderbuffer((size, size), samples=samples)); self.out = gl.texture((size, size), 4); self.out.repeat_x = self.out.repeat_y = False; self.flat = gl.framebuffer([self.out]); self.white = gl.texture((1, 1), 4, b"\xff" * 4)
    def program(self, src):
        if src not in self.programs: self.programs[src] = self.gl.program(vertex_shader=VERT, fragment_shader=src)
        return self.programs[src]
    def geometry(self, n, prog):
        m = self.d["meshes"][n]; k = (n, prog.glo)
        if k not in self.vao:
            piece, start, size, count = m["points"]; raw = np.frombuffer(self.piece(piece), np.uint8)[start:start + size]; cols = []
            for name, d in (("at", 3), ("uv", 2), ("uv2", 2), ("tint", 4), ("number", 1)):
                if name in m and name in prog:
                    o, s, each = m[name]; idx = o + np.arange(count)[:, None] * each + np.arange(d * s)[None]; v = raw[idx].copy().view({4: "<f4", 2: "<f2", 1: "u1"}[s]).astype("f4"); cols.append((name, d, v / 255 if s == 1 else v))
            data = np.hstack([c for *_, c in cols]).astype("f4"); piece, start, size = m["corners"]; total = max(a + c for a, c in m["pieces"]); idx = np.frombuffer(self.piece(piece), "<u4" if size == 4 else "<u2", total, start).astype("u4")
            self.vao[k] = self.gl.vertex_array(prog, [(self.gl.buffer(data.tobytes()), " ".join(f"{d}f" for _, d, _ in cols), *[c for c, *_ in cols])], self.gl.buffer(idx.tobytes()))
        return self.vao[k]
    def draw(self, m, t, sec, clear=(0, 0, 0, 0)):
        g = self.gl; self.fbo.use(); g.viewport = (0, 0, self.size, self.size); self.fbo.color_mask = (True,) * 4; self.fbo.depth_mask = True; self.fbo.clear(*clear); g.enable(g.DEPTH_TEST); g.depth_func = "<="; g.front_face = "cw"; x, z, wide = m["view"]
        for th in m["things"]:
            if "when" in th and not any(a <= t < b for a, b in th["when"]): continue
            p = th["paint"]; look = p.get("look"); src = "#version 300 es\nprecision highp float;\nin vec2 a, b; in vec4 colors; out vec4 o;\nvoid main() { o = vec4(0.0); }" if p.get("cuts") else ("#version 300 es\nprecision highp float;\n" + look_gl.source(look, not p.get("solid")).replace("in vec2 uv;", "in vec2 a; in vec2 b; in vec4 colors;").replace("vec2 q = uv *", "vec2 q = a *").replace(".5", "0.5").replace("00.5", "0.5")) if look else fragment(p)
            pr = self.program(src)
            def put(k, *v):
                if k in pr: pr[k].value = v[0] if len(v) == 1 else tuple(map(float, v))
            units = []
            def tex(k, n):
                if k in pr: self.texture(n).use(len(units)); pr[k].value = len(units); units.append(k)
            at = now(th["at"], sec % th["every"] if "every" in th else t); [put(f"place{r}", *at[r * 4:r * 4 + 4]) for r in range(3)]; s = 2 / wide; put("view", s, -x * s, s, -z * s)
            if "recording" in th:
                r = m["recordings"][th["recording"]]; f = (t * r["rate"]) % r["span"]; i = min(int(f), r["frames"] - 1); k = f - i if i < r["frames"] - 1 else min((f - i) / max(r["span"] - i, 1e-6), 1); w, h = self.d["textures"][r["texture"]][1:3]
                tex("recording", r["texture"]); put("tape", (r["points"], w, h, -(-r["points"] * r["frames"] // w) + 1)) if "tape" in pr else 0; put("frames", (i, (i + 1) % r["frames"])); put("between", float(k))
            elif "tape" in pr: pr["tape"].value = (0, 1, 1, 1)
            if look:
                P, F, C = look_numbers(look, sec); put("part", *now(p["part"], t)); [pr[k].write(v.astype("f4").tobytes()[:pr[k].array_length * v.shape[1] * 4]) for k, v in (("place", P), ("flowPlace", F), ("color", C)) if k in pr]
                tex("picture", look["main"]); tex("mask", look.get("mask", 0)); [(tex(f"texture{i}", e["texture"]), tex(f"flow{i}", e["flow"]) if "flow" in e else 0) for i, e in enumerate(look.get("effects", [])) if "texture" in e]
            elif not p.get("cuts"):
                for k, st in steps(p).items():
                    m3 = (effect_affine if k == "effect" else affine)(st, t, sec).m; put(k + "X", *m3[0]); put(k + "Y", *m3[1]); tex(k + "T", st["texture"])
                    for a, b in (("color", "Color"), ("by", "By"), ("how", "How"), ("push", "Push")):
                        if a in st and isinstance(st[a], list): put(k + b, *now(st[a], t))
                if "flow" in p.get("effect", {}): m3 = flow_affine(p["effect"], t, sec).m; put("flowX", *m3[0]); put("flowY", *m3[1]); tex("flowT", p["effect"]["flow"])
                for a, b in (("color", "color"), ("fade", "fade"), ("dissolve", "dissolve"), ("light", "more")):
                    if a in p: put(b, *now(p[a], t))
                if "ramp" in p: [put({"at": "rampAt"}.get(k, k), *now(v, t)) for k, v in p["ramp"].items()]
            b = th.get("blend"); (g.enable if b else g.disable)(g.BLEND)
            if b: g.blend_func = tuple(BLEND[n] for n in b)
            c = th.get("cull", 2); (g.enable if c else g.disable)(g.CULL_FACE); g.cull_face = "front" if c == 1 else "back"; self.fbo.depth_mask = not th.get("flat"); self.fbo.color_mask = (not p.get("cuts"),) * 4
            mesh = self.d["meshes"][th["mesh"]]; a, n = mesh["pieces"][min(th["piece"], len(mesh["pieces"]) - 1)]; self.geometry(th["mesh"], pr).render(moderngl.TRIANGLES, n, first=a)
        self.fbo.color_mask = (True,) * 4; self.fbo.depth_mask = True; g.disable(g.CULL_FACE); g.front_face = "ccw"; g.copy_framebuffer(self.flat, self.fbo); return self.out
    def picture(self): return np.frombuffer(self.flat.read(components=4), np.uint8).reshape(self.size, self.size, 4)[::-1]
    def points(self, n):
        """a mesh for the card's own painter"""
        m = self.d["meshes"][n]; piece, start, size, count = m["points"]; raw = np.frombuffer(self.piece(piece), np.uint8)[start:start + size]; get = lambda k, d: raw[m[k][0] + np.arange(count)[:, None] * m[k][2] + np.arange(d * m[k][1])[None]].copy().view("<f4" if m[k][1] == 4 else "<f2").astype("f4")
        piece, start, size = m["corners"]; total = max(a + c for a, c in m["pieces"]); return {"pos": get("at", 3), "uv": get("uv", 2), "uv2": np.zeros((count, 2), "f4"), "subs": [np.frombuffer(self.piece(piece), "<u4" if size == 4 else "<u2", total, start).astype("u4")]}
