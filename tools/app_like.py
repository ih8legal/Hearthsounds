"""Scratch: draws whole cards from game-frames.json and Blizzard's server alone, the way the app will."""
import hashlib, io, json, pathlib, struct, time, urllib.request
import moderngl, numpy as np
from PIL import Image, ImageFont
from sound_places import span, take
from lettering import layout, parse, picture
import lettering
VERT = """#version 300 es
precision highp float;
uniform vec4 place[3]; uniform vec4 view; uniform vec4 part1; uniform vec4 part2;
in vec3 at; in vec2 uv; in vec2 uv2; out vec2 a; out vec2 b; out float x;
void main() { vec4 p = vec4(at, 1.0); vec3 w = vec3(dot(place[0], p), dot(place[1], p), dot(place[2], p));
  a = uv * part1.xy + part1.zw; b = uv2 * part2.xy + part2.zw; x = w.x; gl_Position = vec4(w.x * view.x + view.y, w.z * view.z + view.w, -w.y * 0.5, 1.0); }
"""
FRAG = """#version 300 es
precision highp float;
uniform sampler2D first; uniform sampler2D right; uniform sampler2D second; uniform vec4 color; uniform vec4 color2; uniform int paint; uniform float split; uniform bool two;
in vec2 a; in vec2 b; in float x; out vec4 o;
void main() {
  vec4 t = two && a.x >= split ? texture(right, a) : texture(first, a);
  if (paint == 0) o = vec4(t.rgb * color.rgb, 1.0);
  else if (paint == 1) o = vec4(t.rgb, 1.0);
  else if (paint == 2) { vec4 s = texture(second, b); o = vec4(t.rgb * color.rgb * mix(vec3(1.0), s.rgb * color2.rgb * 2.0, s.a * color2.a), 1.0); }
  else if (paint == 3) o = vec4(t.rgb * (two && x >= 0.0 ? color2.rgb : color.rgb), 1.0);
  else if (paint == 4) o = vec4(t.rgb + t.a * 0.8 * color.rgb, 1.0);
  else if (paint == 5) o = vec4(mix(vec3(1.0), min(t.rgb + color.rgb, 1.0), t.a), 1.0);
  else if (paint == 6) o = vec4(mix(vec3(1.0), t.rgb * color.rgb, t.a), 1.0);
  else if (paint == 7) o = t * color;
  else o = vec4(t.rgb * color.rgb * color.a, 0.0);
}
"""
PAINT = ["plain", "bare", "two", "tint", "gem", "shadow", "stain", "clear", "add"]
CACHE = pathlib.Path("/tmp/cache/pieces"); CACHE.mkdir(parents=True, exist_ok=True)

def dxt(data, w, h, alpha):
    b = np.frombuffer(data, np.uint8).reshape(-1, 16 if alpha else 8); n = len(b); c = b[:, 8:] if alpha else b
    c0, c1 = c[:, 0].astype(np.uint16) | c[:, 1].astype(np.uint16) << 8, c[:, 2].astype(np.uint16) | c[:, 3].astype(np.uint16) << 8
    rgb = lambda v: np.stack([(v >> 11 & 31) * 255 / 31, (v >> 5 & 63) * 255 / 63, (v & 31) * 255 / 31], 1)
    p = np.zeros((n, 4, 4), np.float32); p[..., 3] = 255; a, d = rgb(c0), rgb(c1); p[:, 0, :3], p[:, 1, :3] = a, d; big = (c0 > c1) | alpha
    p[:, 2, :3] = np.where(big[:, None], (2 * a + d) / 3, (a + d) / 2); p[:, 3, :3] = np.where(big[:, None], (a + 2 * d) / 3, 0); p[~big, 3, 3] = 0 if not alpha else 255
    idx = (c[:, 4:8, None] >> np.array([0, 2, 4, 6])) & 3; out = p[np.arange(n)[:, None, None], idx]
    if alpha:
        a0, a1 = b[:, 0].astype(np.float32), b[:, 1].astype(np.float32); t = np.zeros((n, 8), np.float32); t[:, 0], t[:, 1] = a0, a1; g = a0 > a1
        for i in range(6): t[:, i + 2] = np.where(g, ((6 - i) * a0 + (1 + i) * a1) / 7, ((4 - i) * a0 + (1 + i) * a1) / 5 if i < 4 else (0 if i == 4 else 255))
        bits = np.zeros(n, np.uint64)
        for i in range(6): bits |= b[:, 2 + i].astype(np.uint64) << np.uint64(8 * i)
        ai = (bits[:, None] >> (np.arange(16, dtype=np.uint64) * np.uint64(3))) & np.uint64(7); out[..., 3] = t[np.arange(n)[:, None], ai.astype(int)].reshape(n, 4, 4)
    return out.reshape(h // 4, w // 4, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(h, w, 4).round().astype(np.uint8)

class Face(lettering.Face):
    def __init__(self, data, high, up):
        self.data, self.high, self.up = data, high, up; self.big = ImageFont.truetype(io.BytesIO(data), 1000, layout_engine=ImageFont.Layout.BASIC); self.wide, self.sizes = {}, {}

class Painter:
    def __init__(self, path="/tmp/cache/game-frames.json", size=(840, 1155), box=(-1.35, 1.45, -1.75, 2.1), samples=4):
        self.d = json.loads(pathlib.Path(path).read_text()); g = self.gl = moderngl.create_standalone_context(backend="egl"); self.size = size; self.px = size[0] / (box[1] - box[0])
        self.prog = g.program(VERT, FRAG); self.fbo = g.framebuffer([g.renderbuffer(size, 4, samples=samples)], g.depth_renderbuffer(size, samples=samples)); self.flat = g.framebuffer([g.renderbuffer(size, 4)])
        x0, x1, z0, z1 = box; self.view = (2 / (x1 - x0), -(x1 + x0) / (x1 - x0), 2 / (z1 - z0), -(z1 + z0) / (z1 - z0)); self.tex, self.vao, self.blobs = {}, {}, {}
        self.white = g.texture((1, 1), 4, b"\xff" * 4); self.faces = []; self.loaded = 0
        for piece, start, size_, high, up in self.d["fonts"]: self.faces.append(Face(self.piece(piece)[start:start + size_], high, up))
        q = np.array([[-.5, -.5, 0, 0, 0, 0, 0], [.5, -.5, 0, 1, 0, 0, 0], [-.5, .5, 0, 0, 1, 0, 0], [.5, .5, 0, 1, 1, 0, 0]], "f4")
        self.vao[-1] = g.vertex_array(self.prog, [(g.buffer(q.tobytes()), "3f 2f 2f", "at", "uv", "uv2")], g.buffer(np.array([0, 1, 2, 2, 1, 3], "u4").tobytes()))
    def fetch(self, file, place):
        key, begins = self.d["files"][file]; f = CACHE / hashlib.sha1(f"{key} {place}".encode()).hexdigest()
        if not f.exists():
            start, size = span(place); at = begins + start
            for go in range(6):
                try: r = urllib.request.Request(f"{self.d['servers'][go % len(self.d['servers'])]}{key[:2]}/{key[2:4]}/{key}", headers={"Range": f"bytes={at}-{at + size - 1}", "User-Agent": "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"}); f.write_bytes(take(urllib.request.urlopen(r, timeout=60).read(), place)); break
                except OSError as e: print("AGAIN", go, repr(e)[:80]); time.sleep(1 + go)
            self.loaded += size
        return f.read_bytes()
    def piece(self, n):
        if n not in self.blobs: file, *place = self.d["pieces"][n]; self.blobs[n] = self.fetch(file, place)
        return self.blobs[n]
    def texture(self, n):
        if n not in self.tex:
            file, w, h, kind, across, up, *place = self.d["textures"][n]; raw = self.fetch(file, place)
            im = dxt(raw, w, h, kind == 12) if kind in (10, 12) else np.frombuffer(raw, np.uint8).reshape(h, w, -1)
            if im.shape[2] == 3: im = np.dstack([im, np.full((h, w), 255, np.uint8)])
            self.tex[n] = self.upload(im, across == 0, up == 0)
        return self.tex[n]
    def upload(self, im, across=False, up=False):
        """The lowest row comes first."""
        t = self.gl.texture((im.shape[1], im.shape[0]), 4, im.tobytes()); t.build_mipmaps(); t.anisotropy = 4.0; t.repeat_x, t.repeat_y = across, up; return t
    def mesh(self, n):
        if n not in self.vao:
            m = self.d["meshes"][n]; piece, start, count, each = m["points"]; raw = np.frombuffer(self.piece(piece), np.uint8)[start:start + count * each].reshape(count, each); out = np.zeros((count, 7), "f4"); out[:, :3] = raw[:, :12].copy().view("<f4")
            for name, col in (("uv", 3), ("uv2", 5)):
                if name in m: at, size = m[name]; out[:, col:col + 2] = raw[:, at:at + 2 * size].copy().view("<f4" if size == 4 else "<f2")
            piece, start, size = m["corners"]; total = max(a + c for a, c in m["pieces"]); idx = np.frombuffer(self.piece(piece), "<u4" if size == 4 else "<u2", total, start).astype("u4")
            self.vao[n] = self.gl.vertex_array(self.prog, [(self.gl.buffer(out.tobytes()), "3f 2f 2f", "at", "uv", "uv2")], self.gl.buffer(idx.tobytes()))
        return self.vao[n]
    def own(self, m):
        """a mesh that isn't in the lists"""
        out = np.hstack([m["pos"], m["uv"], m["uv2"]]).astype("f4"); return self.gl.vertex_array(self.prog, [(self.gl.buffer(out.tobytes()), "3f 2f 2f", "at", "uv", "uv2")], self.gl.buffer(np.concatenate(m["subs"]).astype("u4").tobytes()))
    def set(self, **v):
        for k, x in v.items(): self.prog[k].value = x
    def frame(self, card, golden=False):
        """`card`: kind, has (conditions), classes, art (texture), rarity, mark, faction, runes, tints."""
        g = self.gl; f = self.d["frames"][card["kind"]][golden if isinstance(golden, str) else "golden" if golden else "normal"]; self.fbo.use(); self.fbo.clear(0, 0, 0, 0); g.enable(moderngl.DEPTH_TEST); g.disable(moderngl.CULL_FACE); self.set(view=self.view)
        model = None
        if card.get("open"):
            part = next(p for p in f["parts"] if "model" in p.get("use", ())); at = part["at"]; self.set(place=[tuple(at[i:i + 4]) for i in (0, 4, 8)], part1=(1., 1., 0., 0.), part2=(1., 1., 0., 0.), color=(1., 1., 1., 1.), color2=(1., 1., 1., 1.), paint=0, split=0., two=False); g.disable(moderngl.BLEND); self.fbo.color_mask = (False,) * 4; (card.get("plane") or self.mesh(part["mesh"])).render(moderngl.TRIANGLES); self.fbo.color_mask = (True,) * 4
        for part in [*f["parts"], None]:
            if part is None:
                if model and card.get("model"): self.model(model, card["model"], card.get("plane"))
                break
            if not card["has"].issuperset(part.get("only", ())): continue
            use = part.get("use", ()); tex = [t and (self.white if t[0] < 0 else self.texture(t[0]), t[1:]) for t in part["textures"]]
            first, st1 = tex[0] or (self.white, (1, 1, 0, 0)); right = first; two = False; second, st2 = (tex[1] if len(tex) > 1 and tex[1] else (self.white, (1, 1, 0, 0))); col = part["colors"]; c1 = col[0] if col else (1, 1, 1, 1); c2 = col[1] if len(col) > 1 else (1, 1, 1, 1)
            if "art" in use:
                if "model" in card["has"]: continue
                first = card["art"]
            if "backdrop" in use: c1 = card["backdrop"]
            if "model" in use: model = part; continue
            if "class" in use:
                l = self.d["classes"][card["kind"]]; cl = card["classes"]; two = len(cl) == 2; first = self.texture(l[cl[0]][int(two)]); right = self.texture(l[cl[-1]][int(two)])
            if "class color" in use: c1, c2 = (*card["tints"][0], 1), (*card["tints"][-1], 1); two = len(card["tints"]) == 2
            if "gem" in use: st1, c1 = self.d["gems"][card["rarity"]]
            for u in use:
                if u.startswith("rune "): t = self.d["runes"][card["runes"][int(u[5:]) - 1]]; first, st1 = self.texture(t[0]), t[1:]
                if u.startswith("faction"): t = self.d["factions"][card["faction"]][u == "faction icon"]; first, st1 = self.texture(t[0]), t[1:]
            if "mark" in use:
                if card.get("mark") is None: c2 = (*c2[:3], 0)
                else: second = self.texture(card["mark"])
            k = part["paint"]; at = part["at"]; self.set(place=[tuple(at[i:i + 4]) for i in (0, 4, 8)], part1=tuple(map(float, st1)), part2=tuple(map(float, st2)), color=tuple(map(float, c1)), color2=tuple(map(float, c2)), paint=PAINT.index(k), split=float(part.get("split", 0)), two=two)
            for i, (n, t) in enumerate((("first", first), ("right", right), ("second", second))): t.use(i); self.prog[n].value = i
            see = k in ("shadow", "stain", "clear", "add")
            if k == "add": g.enable(moderngl.BLEND); g.blend_func = (moderngl.ONE, moderngl.ONE, moderngl.ONE, moderngl.ONE)
            elif see: g.enable(moderngl.BLEND); g.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA, moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA) if k == "clear" else (moderngl.DST_COLOR, moderngl.ZERO, moderngl.ZERO, moderngl.ONE)
            else: g.disable(moderngl.BLEND)
            self.fbo.depth_mask = not see; v = card.get("wall") if "backdrop" in use and card.get("wall") else self.mesh(part["mesh"]); a, n = (0, v.vertices) if v is card.get("wall") else self.d["meshes"][part["mesh"]]["pieces"][min(part["piece"], len(self.d["meshes"][part["mesh"]]["pieces"]) - 1)] if part["mesh"] >= 0 else (0, 6); v.render(moderngl.TRIANGLES, n, first=a); self.fbo.depth_mask = True
    def model(self, part, texture, plane=None):
        g = self.gl; at = part["at"]; self.set(place=[tuple(at[i:i + 4]) for i in (0, 4, 8)], part1=(1., 1., 0., 0.), part2=(1., 1., 0., 0.), color=(1., 1., 1., 1.), color2=(1., 1., 1., 1.), paint=7, split=0., two=False); texture.use(0); self.prog["first"].value = 0
        g.enable(moderngl.BLEND); g.blend_func = (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA); self.fbo.depth_mask = False; (plane or self.mesh(part["mesh"])).render(moderngl.TRIANGLES); self.fbo.depth_mask = True
    def texts(self, card, golden=False):
        g = self.gl; f = self.d["frames"][card["kind"]][golden if isinstance(golden, str) else "golden" if golden else "normal"]
        for name, T in f["texts"].items():
            s = card["texts"].get(name)
            if not s: continue
            face = self.faces[T["font"]]; lines, fixed = parse(s); em, out = layout(T, face, lines, fixed); bent = "mesh" in T; im, W, H = picture(T, face, out, em, 600, T.get("outline", 0), .06, 0 if bent else .1)
            t = self.upload(im[::-1]); at = T["at"] if bent else [x * (W, H, 1, 1)[i % 4] for i, x in enumerate(T["at"])]
            self.set(place=[tuple(at[i:i + 4]) for i in (0, 4, 8)], part1=(1., 1., 0., 0.), part2=(1., 1., 0., 0.), color=(1., 1., 1., 1.), color2=(1., 1., 1., 1.), paint=7, split=0., two=False); t.use(0); self.prog["first"].value = 0
            g.enable(moderngl.BLEND); g.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA, moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA; g.disable(moderngl.DEPTH_TEST); self.mesh(T["mesh"] if bent else -1).render(moderngl.TRIANGLES); g.enable(moderngl.DEPTH_TEST); t.release()
    def shot(self):
        self.gl.copy_framebuffer(self.flat, self.fbo); return np.frombuffer(self.flat.read(components=4), np.uint8).reshape(self.size[1], self.size[0], 4)[::-1]
