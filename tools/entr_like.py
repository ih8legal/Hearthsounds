"""Scratch: paints entrances with the app's own particles and paint programs."""
import hashlib, json, pathlib, subprocess, time, urllib.request
import moderngl, numpy as np
from PIL import Image, ImageDraw
from app_like import dxt
from sound_places import span, take
JARS = pathlib.Path(__file__).parent / "jars"; CACHE = pathlib.Path("/tmp/cache/pieces"); CACHE.mkdir(parents=True, exist_ok=True)
FACTORS = [moderngl.ZERO, moderngl.ONE, moderngl.DST_COLOR, moderngl.SRC_COLOR, moderngl.ONE_MINUS_DST_COLOR, moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_COLOR, moderngl.DST_ALPHA, moderngl.ONE_MINUS_DST_ALPHA, 0x0308, moderngl.ONE_MINUS_SRC_ALPHA]
FLAT = """#version 300 es
precision highp float; uniform vec4 place0, place1, place2, view; uniform float near; in vec2 at; out vec2 a;
void main() { vec4 p = vec4(at.x, 0.0, at.y, 1.0); a = at; vec3 q = vec3(dot(place0, p), dot(place1, p), dot(place2, p)); float w = 1.0 - q.y * near; gl_Position = vec4(q.x * view.x + view.y * w, q.z * view.z + view.w * w, -q.y / 40.0 * w, w); }
"""
CARD = """#version 300 es
precision highp float; in vec2 a; out vec4 o; uniform vec2 size;
void main() { vec2 d = abs(a) / size; float e = max(d.x, d.y); if (e > 1.0) discard; o = e > 0.93 ? vec4(0.75, 0.55, 0.2, 1.0) : a.y > 0.0 ? vec4(0.35, 0.25, 0.5, 1.0) : vec4(0.85, 0.78, 0.62, 1.0); }
"""
TOKEN = """#version 300 es
precision highp float; in vec2 a; out vec4 o; uniform vec4 box; uniform sampler2D picture;
void main() { vec2 p = (a - box.xz) / (box.yw - box.xz); if (min(p.x, p.y) < 0.0 || max(p.x, p.y) > 1.0) discard; o = texture(picture, p); if (o.a < 0.02) discard; }
"""
def play(jobs):
    """jobs: [(json file, out name, moments)]"""
    cp = ":".join(map(str, JARS.glob("*.jar"))); r = subprocess.run(["java", "-Xmx3g", "-cp", cp, "io.github.ih8legal.hearthsounds.entrances.PreviewKt", *[f"{a}|{b}|{c}" for a, b, c in jobs]], capture_output=True, text=True); print(r.stdout[-3000:], r.stderr[-3000:])
class Shower:
    def __init__(self, size=(330, 380), wide=8.0, samples=4):
        g = self.gl = moderngl.create_standalone_context(backend="egl"); self.size = size; self.wide = wide
        self.fbo = g.framebuffer([g.renderbuffer(size, 4, samples=samples)], g.depth_renderbuffer(size, samples=samples)); self.flat = g.framebuffer([g.renderbuffer(size, 4)]); self.card = g.program(FLAT, CARD); self.token = g.program(FLAT, TOKEN); q = np.array([-2, -2.5, 2, -2.5, -2, 2.5, 2, 2.5], "f4"); self.quad = g.vertex_array(self.card, [(g.buffer(q.tobytes()), "2f", "at")]); self.quad2 = g.vertex_array(self.token, [(g.buffer(q.tobytes()), "2f", "at")])
        self.view = (2 / wide, 0.0, 2 / wide * size[0] / size[1], 0.0)
    def fetch(self, d, file, place):
        key, begins = d["files"][file].values(); f = CACHE / hashlib.sha1(f"{key} {begins} {place}".encode()).hexdigest()
        if not f.exists():
            start, size = span(place); at = begins + start
            for go in range(6):
                try: r = urllib.request.Request(f"{d['servers'][go % len(d['servers'])]}{key[:2]}/{key[2:4]}/{key}", headers={"Range": f"bytes={at}-{at + size - 1}", "User-Agent": "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"}); f.write_bytes(take(urllib.request.urlopen(r, timeout=60).read(), place)); break
                except OSError as e: print("AGAIN", go, repr(e)[:80]); time.sleep(1 + go)
        return f.read_bytes()
    def texture(self, n):
        if n not in self.tex:
            file, w, h, kind, across, up, *place = self.d["textures"][n]; raw = self.fetch(self.d, file, place)
            im = dxt(raw, w, h, kind == 12) if kind in (10, 12) else np.frombuffer(raw, np.uint8)[:h * w * {3: 3, 4: 4, 1: 1, 5: 4, 14: 4}[kind]].reshape(h, w, -1)
            if im.shape[2] == 3: im = np.dstack([im, np.full((h, w), 255, np.uint8)])
            if im.shape[2] == 1: im = np.dstack([np.full((h, w, 3), 255, np.uint8), im])
            if kind == 5: im = im[..., [1, 2, 3, 0]]
            if kind == 14: im = im[..., [2, 1, 0, 3]]
            t = self.gl.texture((w, h), 4, np.ascontiguousarray(im).tobytes()); t.build_mipmaps(); t.repeat_x, t.repeat_y = across == 0, up == 0; self.tex[n] = t
        return self.tex[n]
    def mesh(self, n, prog):
        """the points of a mesh for a program"""
        key = n, prog.glo
        if key not in self.vaos:
            if n not in self.points:
                if n < 0:
                    s = .5 if n == -1 else 5; xs = [-s, s, -s, s]; ys = [-s, -s, s, s]
                    at = np.array([[x, y, 0] if n == -1 else [x, 0, y] for x, y in zip(xs, ys)], "f4"); uv = np.array([[0, 0], [1, 0], [0, 1], [1, 1]], "f4") if n == -1 else np.array([[1, 1], [0, 1], [1, 0], [0, 0]], "f4")
                    self.points[n] = {"at": at, "uv": uv, "normal": np.tile(np.array([[0, 0, -1] if n == -1 else [0, 1, 0]], "f4"), (4, 1))}, np.array([0, 2, 1, 1, 2, 3], "u4"), [[0, 6]]
                else:
                    m = self.d["meshes"][n]; piece, start, size, count = m["points"]; raw = np.frombuffer(self.piece(piece), np.uint8)[start:start + size]; got = {}
                    for f, many in (("at", 3), ("uv", 2), ("uv2", 2), ("tint", 4), ("normal", 3), ("weights", 0), ("holders", 0)):
                        if f in m:
                            b, s, each = m[f][:3]; many = many or m[f][3]; idx = b + np.arange(count)[:, None] * each + np.arange(s * many)[None]; v = raw[idx].copy(); got[f] = v.view("<u4" if s == 4 else "<u2" if s == 2 else "u1").astype("f4") if f == "holders" else v.view("<f4") if s == 4 else v.view("<f2").astype("f4") if s == 2 else v.astype("f4") / 255
                    piece, start, size = m["corners"]; total = max(a + c for a, c in m["pieces"]); self.points[n] = got, np.frombuffer(self.piece(piece), "<u4" if size == 4 else "<u2", total, start).astype("u4"), m["pieces"]
            got, idx, _ = self.points[n]
            if "holders" in got and "weights" not in got: got["weights"] = np.ones((len(got["at"]), 1), "f4")
            for f, usual in (("tint", (1, 1, 1, 1)), ("normal", (0, 1, 0))):
                if f not in got: got[f] = np.tile(np.array(usual, 'f4'), (len(got['at']), 1))
            bufs = [(self.gl.buffer(np.ascontiguousarray(got[f]).tobytes()), f"{got[f].shape[1]}f", f) for f in got if f in prog]
            self.vaos[key] = self.gl.vertex_array(prog, bufs, self.gl.buffer(idx.tobytes())); self.has[key] = set(got)
        return self.vaos[key], self.points[n][2]
    def piece(self, n):
        if n not in self.blobs: file, *place = self.d["pieces"][n]; self.blobs[n] = self.fetch(self.d, file, place)
        return self.blobs[n]
    def load(self, path):
        self.d = json.loads(pathlib.Path(path).read_text()); self.tex, self.vaos, self.has, self.points, self.blobs = {}, {}, {}, {}, {}
    def set(self, prog, name, v):
        if name in prog:
            try: prog[name].value = tuple(v) if len(v) > 1 else v[0]
            except Exception as e: print("SET", name, v, repr(e)[:80])
    def frames(self, path, played, only=None, backdrop=(.60, .45, .24), token=None, box=(-1.3, 1.3, -1.45, 1.55)):
        """[(time, picture)]"""
        self.raw = []; self.load(path); g = self.gl; p = json.loads(pathlib.Path(played + ".json").read_text()); floats = np.fromfile(played + ".bin", "<f4"); progs = {}; out = []; vert = p["vertex"]
        if token is not None: pic_ = g.texture((token.shape[1], token.shape[0]), 4, np.ascontiguousarray(token[::-1]).tobytes()); pic_.build_mipmaps()
        for f in p["frames"]:
            self.fbo.use(); self.fbo.color_mask = (True,) * 4; self.fbo.depth_mask = True; self.fbo.clear(0, 0, 0, 0); g.enable(moderngl.DEPTH_TEST); g.depth_func = "<="; g.front_face = "cw"
            if f["card"]:
                g.disable(moderngl.BLEND); g.disable(moderngl.CULL_FACE); m = f["card"]
                c = self.card if token is None else self.token
                for i in range(3): self.set(c, f"place{i}", m[i * 4:i * 4 + 4])
                self.set(c, "view", self.view); self.set(c, "near", [1 / 32]); self.set(c, "size", [1.15, 1.6]); self.set(c, "box", box)
                if token is not None: pic_.use(0); c["picture"].value = 0; g.enable(moderngl.BLEND); g.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
                (self.quad if token is None else self.quad2).render(moderngl.TRIANGLE_STRIP)
            for d in f["draws"]:
                i = d["thing"]
                if only is not None and i not in only: continue
                t = self.d["things"][i]; paint = t["paint"]
                if i not in progs:
                    try: progs[i] = g.program(p["vertexWithBones"] if t.get("bones") else vert, p["programs"][i]["fragment"])
                    except Exception as e: print("PROGRAM", i, repr(e)[:600]); progs[i] = None
                prog = progs[i]
                if not prog: continue
                place = d.get("place") or [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
                for k in range(3): self.set(prog, f"place{k}", place[k * 4:k * 4 + 4])
                self.set(prog, "view", self.view); self.set(prog, "near", [1 / 32]); self.set(prog, "tone", d.get("tone") or [1, 1, 1, 1]); self.set(prog, "tape", [0, 1, 1, 1]); self.set(prog, "frames", [0, 0])
                for name, v in d["numbers"].items(): self.set(prog, name, v)
                if d.get("bones") and "bones" in prog:
                    b = np.zeros(900, "f4"); b[:len(d["bones"])] = d["bones"]; prog["bones"].write(b.tobytes()); prog["held"].value = self.d["meshes"][t["mesh"]]["holders"][3]
                for unit, (name, n) in enumerate(p["programs"][i]["textures"].items()): 
                    if name in prog: self.texture(n).use(unit); prog[name].value = unit
                if "recording" in prog: prog["recording"].value = 15
                self.fbo.depth_mask = not t.get("flat", False); self.fbo.color_mask = (not paint.get("cuts", False),) * 4
                if "blend" in t: g.enable(moderngl.BLEND); g.blend_func = tuple(FACTORS[b] for b in t["blend"])
                else: g.disable(moderngl.BLEND)
                cull = t.get("cull", 2)
                if "count" in d or cull not in (1, 2): g.disable(moderngl.CULL_FACE)
                else: g.enable(moderngl.CULL_FACE); g.cull_face = "front" if cull == 1 else "back"
                if "count" in d:
                    v = floats[d["offset"]:d["offset"] + d["count"] * 36]; idx = (np.arange(d["count"])[:, None] * 4 + np.array([[0, 1, 2, 2, 1, 3]])).astype("u4"); vb, ib = g.buffer(v.tobytes()), g.buffer(idx.tobytes()); parts = ["3f" if "at" in prog else "12x", "2f" if "uv" in prog else "8x", "4f" if "tint" in prog else "16x"]; names = [x for x in ("at", "uv", "tint") if x in prog]
                    va = g.vertex_array(prog, [(vb, " ".join(parts), *names)], ib); va.render(moderngl.TRIANGLES); va.release(); vb.release(); ib.release()
                else:
                    va, pieces = self.mesh(t["mesh"], prog); a, n = pieces[min(t.get("piece", 0), len(pieces) - 1)]
                    va.render(moderngl.TRIANGLES, n, first=a)
            self.fbo.color_mask = (True,) * 4; self.fbo.depth_mask = True; g.copy_framebuffer(self.flat, self.fbo); im = np.frombuffer(self.flat.read(components=4), np.uint8).reshape(self.size[1], self.size[0], 4)[::-1].astype("f4") / 255; self.raw.append(im)
            board = np.array(backdrop, "f4")[None, None] * np.array(f.get("shade") or [1, 1, 1], "f4") * (1 - .12 * ((np.indices(self.size[::-1]).sum(0) // 24) % 2))[..., None]; pic = np.clip(im[..., :3] + board * (1 - im[..., 3:]), 0, 1); out.append((f["time"], Image.fromarray((pic * 255).astype("u1"))))
        for t in self.tex.values() if not getattr(self, 'keep', False) else (): t.release()
        return out
def sheet(frames, across=6, title=""):
    w, h = frames[0][1].size; rows = (len(frames) + across - 1) // across; s = Image.new("RGB", (w * across, h * rows + 14), (20, 20, 20)); dr = ImageDraw.Draw(s); dr.text((4, 1), title, (255, 255, 255))
    for i, (t, im) in enumerate(frames): s.paste(im, (i % across * w, 14 + i // across * h)); dr.text((i % across * w + 4, 16 + i // across * h), f"{t:.2f}", (255, 255, 255))
    return s
def one_by_one(shower, path, played, across=8):
    """each thing alone, at the middle of when it can be seen"""
    p = json.loads(pathlib.Path(played + ".json").read_text()); d = json.loads(pathlib.Path(path).read_text()); at = {}
    for k, f in enumerate(p["frames"]):
        for x in f["draws"]: at.setdefault(x["thing"], []).append(k)
    cells = []
    for i, t in enumerate(d["things"]):
        ks = sorted(set(at.get(i, [])))
        if not ks: print("NEVER", i, t.get("about")); continue
        k = ks[len(ks) // 2]; one = json.loads(json.dumps({**p, "frames": [{**p["frames"][k], "card": None}]})); pathlib.Path("/tmp/one.json").write_text(json.dumps(one)); pathlib.Path("/tmp/one.bin").write_bytes(pathlib.Path(played + ".bin").read_bytes())
        time_, im = shower.frames(path, "/tmp/one", only={i})[0]; im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS); dr = ImageDraw.Draw(im); about = t.get("about", ["", "", ""]); dr.text((2, 1), f"{i} {time_:.1f}s", (255, 255, 255)); dr.text((2, 11), about[0][:26], (255, 255, 180)); cells.append(im)
        print("THING", i, "seen", [round(p["frames"][ks[0]]["time"], 2), round(p["frames"][ks[-1]]["time"], 2)], about, "blend", t.get("blend"), "queue", t.get("q"), {a: b for a, b in t["paint"].items() if a not in ("look",)} if len(json.dumps(t["paint"])) < 700 else json.dumps(t["paint"])[:700], "plays", t.get("plays"))
    if not cells: return None
    w, h = cells[0].size; rows = (len(cells) + across - 1) // across; s = Image.new("RGB", (w * across, h * rows))
    for n, im in enumerate(cells): s.paste(im, (n % across * w, n // across * h))
    return s
