"""Scratch: the golden art's program for OpenGL, after LookShader.kt (effects only)."""
import math
import numpy as np
class A:
    def __init__(s, m): s.m = np.array(m, float)
    def then(s, o): return A(o.m @ s.m)
    @staticmethod
    def move(x, y): return A([[1, 0, x], [0, 1, y], [0, 0, 1]])
    @staticmethod
    def size(w, h, x, y): return A([[w, 0, x - w * x], [0, h, y - h * y], [0, 0, 1]])
    @staticmethod
    def turn(a, x, y): c, s = math.cos(a), math.sin(a); return A([[c, s, x - c * x - s * y], [-s, c, y + s * x - c * y], [0, 0, 1]])
def swayed(e, t): sp, x, y, sx, sy = e.get("sway", [0] * 5); w = math.sin(t * sp); return w * x + sx, w * y + sy
def place(e, t):
    if e.get("flow") is not None: a, x, y, w, h = e["flowAt"]; return A.turn(a, .5, .5).then(A.move(x, y)).then(A.size(w, h, 0, 0))
    x, y = swayed(e, t); s = e.get("size", [1, 1])
    if "turn" in e: sp, tx, ty = e["turn"]; return A.move(-tx, -ty).then(A.size(*s, 0, 0)).then(A.turn(sp * t + x, 0, 0)).then(A.move(.5, .5))
    a, sx, sy = e.get("scroll", [0, 0, 0]); return A.turn(a, .5, .5).then(A.move(sx * t + x, sy * t + y)).then(A.size(*s, 0, 0))
def flow_place(e, t): x, y = swayed(e, t); s = e.get("size", [1, 1]); sc = e.get("scroll", [0, 0, 0]); return A.size(*s, 0, 0).then(A.move(sc[1] * t + x, sc[2] * t + y))
def strength(e, t):
    if "pulse" not in e: return 1.
    a, sp, su, br = e["pulse"]; return 1 + a * (min(max((math.sin(t * sp) + br) * su, 0), 1) - 1)
def source(look, alpha=False):
    es = {i: e for i, e in enumerate(look.get("effects", [])) if e.get("texture") is not None}; covers = look.get("covers") == 1; mix = look.get("mix", [0, 0]); warp = look.get("warp", [1, 1]); o = []
    o.append("in vec2 uv; out vec4 o; uniform vec4 part; uniform sampler2D picture, mask" + "".join(f", texture{i}" + (f", flow{i}" if es[i].get("flow") is not None else "") for i in es) + "; uniform vec3 place[8]; uniform vec3 flowPlace[8]; uniform vec4 color[4];")
    o.append("vec2 at(vec3 a, vec3 b, vec3 p){ return vec2(dot(a, p), dot(b, p)); }\nvoid main(){ vec2 q = uv * part.xy + part.zw; vec3 here = vec3(q, 1.); vec4 m = " + ("texture(mask, q)" if look.get("mask") is not None else "vec4(1.)") + "; float shift = 0.;")
    for i, e in es.items():
        o.append(f"vec2 p{i} = at(place[{2 * i}], place[{2 * i + 1}], here); float f{i} = 1.;")
        if e.get("flow") is not None: o.append(f"vec4 w{i} = texture(flow{i}, p{i}); p{i} = at(flowPlace[{2 * i}], flowPlace[{2 * i + 1}], vec3(w{i}.xy, 1.)); f{i} = w{i}.z;")
        o.append(f"vec4 t{i} = texture(texture{i}, p{i});")
        if i < 3: o.append(f"t{i} = abs({float(e.get('invert', 0))} - t{i});")
        if e.get("push"): o.append(f"shift += (t{i}.r - .5) * m[{i}] * {float(e['push'])};")
        o.append(f"t{i} *= f{i};")
    light = lambda i: f"t{i}.rgb * color[{i}].rgb * m[{i}]" if i in es else "vec3(0.)"
    o.append(f"vec3 a = {light(0)}; vec3 b = {light(1)}; a = mix((a + b) * .5, a * b, {float(mix[0])});")
    if not covers: o.append(f"b = {light(2)}; a = mix((a + b) * .5, a * b, {float(mix[1])});")
    o.append(f"vec4 whole = texture(picture, q + shift * vec2({float(warp[0])}, {float(warp[1])})); vec3 c = whole.rgb; c += clamp({'m.r + m.g' if covers else 'm.r + m.g + m.b'}, 0., 1.) * (a + {float(look.get('glow', 0))});")
    if covers and 2 in es: o.append("c = mix(c, t2.rgb * color[2].rgb, t2.a * m.b * color[2].a);")
    if 3 in es: o.append("c = clamp(c, 0., 1.); vec3 d = t3.rgb * color[3].rgb;" + ("c += d * m.a * color[3].a;" if look.get("adds") == 1 else "c = mix(c, d, t3.a * m.a * color[3].a);"))
    o.append(f"o = vec4(c, {'whole.a' if alpha else '1.'}); }}"); return "\n".join(o)
def numbers(look, t):
    P, F, C = np.zeros((8, 3)), np.zeros((8, 3)), np.zeros((4, 4))
    for i, e in enumerate(look.get("effects", [])):
        if e.get("texture") is None: continue
        P[2 * i:2 * i + 2] = place(e, t).m[:2]; F[2 * i:2 * i + 2] = flow_place(e, t).m[:2]; s = strength(e, t); cov = i == 3 or (i == 2 and look.get("covers") == 1); C[i] = [c * (1 if cov and k < 3 else s) for k, c in enumerate(e["color"])]
    return P, F, C
