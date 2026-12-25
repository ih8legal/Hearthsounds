"""Scratch: draws whole cards from the lists that the app will get, with GL like the app will."""
import collections, json, math, sys
import moderngl, numpy as np
import card_frames as cf

CLASSES = "NEUTRAL DEATHKNIGHT DEMONHUNTER DRUID HUNTER MAGE PALADIN PRIEST ROGUE SHAMAN WARLOCK WARRIOR".split()
LISTS = {"Ally": "minionCardTextures", "Ability": "spellCardTextures", "Weapon": "weaponCardTextures", "Hero": "heroCardTextures", "Location": "locationCardTextures"}
KIND = {"MINION": "Ally", "SPELL": "Ability", "WEAPON": "Weapon", "HERO": "Hero", "LOCATION": "Location"}

def neutral(d, node):
    ids = {node["id"], *(p["id"] for p in node["parts"])}
    if "draw" in node: ids.add(node["draw"]["id"])
    below = [neutral(d, b) for b in node["below"]]
    for p in node["parts"]:
        r = p.get("fields", {}).get("m_Prefab") if p.get("class") == "NestedPrefab" else None
        if r and r.split(".prefab")[0] in d["prefabs"]:
            n = dict(neutral(d, d["prefabs"][r.split(".prefab")[0]]["tree"])); (x, y, z), q, s = d["prefabs"][r.split(".prefab")[0]]["tree"]["place"]
            n["at"] = cf.matrix((0, 0, 0), q, s); below.append(n)
    m = node.get("mesh")
    return {"name": node["name"], "active": node["active"], "ids": ids, "at": cf.matrix(*node["place"]), "drawn": bool(node.get("draw", {}).get("on")), "mesh": m if m in d["meshes"] else "quad" if m and m.endswith("|10210") else None,
            "materials": node.get("draw", {}).get("materials", []), "scripts": [(p["class"], p["fields"]) for p in node["parts"] if p.get("class")], "below": below}

def frames(d):
    switch = d["prefabs"]["Colors"]["tree"]["parts"][0]["fields"]; out = {}
    marks = {d["refs"][r] for r in (*d["marks"].values(), *d["own_marks"].values())} | {k for k, t in d["textures"].items() if t["name"] == "GenFX_Set1_Icon"}
    classes = {t: [d["refs"].get(r) for r in switch[l][:23]] for t, l in LISTS.items()}
    names = {t["name"]: k for k, t in d["textures"].items()}
    d["meshes"]["quad"] = {"name": "quad", "count": 4, "pos": np.array([[-.5, -.5, 0], [.5, -.5, 0], [-.5, .5, 0], [.5, .5, 0]], "f4"), "uv0": np.array([[0, 0], [1, 0], [0, 1], [1, 1]], "f4"), "index": np.array([0, 3, 1, 3, 0, 2], "u4"), "wide": 4, "sub": [(0, 6, 0, 0)]}
    for name, x in d["prefabs"].items():
        actor = next((p["fields"] for p in x["tree"]["parts"] if p.get("class") == "Actor"), None)
        if not actor: continue
        t = neutral(d, x["tree"]); t["at"] = cf.NOWHERE
        t["below"] = [b for b in t["below"] if b["name"] == "RootObject"]
        own = set(classes.get(name, []))
        for k, tex in d["textures"].items():
            if tex["name"].startswith(("Card_Inhand_Minion_", "Card_Inhand_Ability_Warl", "Card_Inhand_Weapon_Warl", "Card_Inhand_Hero_Druid", "Card_InHand_Location_Mage")): own.add(k)
        if (name, "m_spellDescriptionMeshSchool") in d["extra"]:
            def twice(n):
                n["below"] = [twice(b) for b in n["below"]]
                if n["name"] == "Description_mesh": n["mesh"] = "school"
                return n
            twice(t); 
        bends = {}
        def look(n, at, path=""):
            for b in n["below"]: look(b, cf.times(at, b["at"]))
            if n["mesh"] and "urvedText" in n["name"]: bends["name"] = (n["mesh"], at)
        look(t, cf.NOWHERE)
        out[name] = cf.frame(t, actor, d["materials"], own if "Premium" not in name and "Diamond" not in name else set(), marks)
        if "name" in bends and "name" in out[name]["texts"]: out[name]["texts"]["name"].update(mesh=bends["name"][0], bend=bends["name"][1])
    return out, classes

VERT = """#version 300 es
precision highp float;
uniform vec4 rows[3]; uniform vec4 view; uniform vec4 st1; uniform vec4 st2;
in vec3 pos; in vec2 uv; in vec2 uv2; out vec2 a; out vec2 b; out float x;
void main() { vec4 p = vec4(pos, 1.0); vec3 w = vec3(dot(rows[0], p), dot(rows[1], p), dot(rows[2], p));
  a = uv * st1.xy + st1.zw; b = uv2 * st2.xy + st2.zw; x = w.x; gl_Position = vec4(w.x * view.x + view.y, w.z * view.z + view.w, -w.y * 0.25, 1.0); }
"""
FRAG = """#version 300 es
precision highp float;
uniform sampler2D first; uniform sampler2D other; uniform sampler2D second; uniform vec4 color; uniform vec4 color2; uniform int paint; uniform float split;
in vec2 a; in vec2 b; in float x; out vec4 o;
void main() {
  vec4 t = split > 0.0 && a.x < split ? texture(other, a) : texture(first, a);
  if (paint == 0) o = vec4(t.rgb * color.rgb, 1.0);
  else if (paint == 1) o = vec4(t.rgb, 1.0);
  else if (paint == 2) { vec4 s = texture(second, b); o = vec4(t.rgb * color.rgb * mix(vec3(1.0), s.rgb * color2.rgb * 2.0, s.a * color2.a), 1.0); }
  else if (paint == 3) o = vec4(t.rgb * (x > 0.0 && split > 0.0 ? color2.rgb : color.rgb), 1.0);
  else if (paint == 4) o = vec4(t.rgb + t.a * 0.8 * color.rgb, 1.0);
  else if (paint == 5) o = vec4(mix(t.rgb, vec3(1.0), color.rgb), 1.0);
  else if (paint == 6) o = vec4(mix(vec3(1.0), t.rgb * color.rgb, t.a), 1.0);
  else o = t * color;
}
"""
PAINT = ["plain", "bare", "two", "tint", "gem", "shadow", "stain", "clear"]

class Cards:
    def __init__(self, d, size=(840, 1155), box=(-1.35, 1.45, -1.75, 2.1), samples=4):
        self.d, self.size = d, size; self.frames, self.classes = frames(d); g = self.gl = moderngl.create_standalone_context(backend="egl")
        self.prog = g.program(VERT, FRAG); self.fbo = g.framebuffer([g.renderbuffer(size, 4, samples=samples)], g.depth_renderbuffer(size, samples=samples)); self.flat = g.framebuffer([g.renderbuffer(size, 4)])
        x0, x1, z0, z1 = box; self.view = (2 / (x1 - x0), -(x1 + x0) / (x1 - x0), 2 / (z1 - z0), -(z1 + z0) / (z1 - z0)); self.tex, self.vao = {}, {}
        from lettering import Face
        self.faces = {k: Face(v) for k, v in d["fonts"].items()}
        self.white = self.texture("white", np.full((4, 4, 4), 255, np.uint8))
    def texture(self, k, image=None):
        if k not in self.tex:
            im = self.d["textures"][k]["image"] if image is None else image
            t = self.gl.texture((im.shape[1], im.shape[0]), 4, im[::-1].tobytes()); t.build_mipmaps(); t.anisotropy = 8.0
            w = self.d["textures"].get(k, {}).get("wrap", (1, 1)); t.repeat_x, t.repeat_y = w[0] == 0, w[1] == 0; self.tex[k] = t
        return self.tex[k]
    def mesh(self, k):
        if k not in self.vao:
            m = self.d["meshes"][k]; z = np.zeros((m["count"], 2), "f4"); data = np.hstack([m["pos"][:, :3], m.get("uv0", z)[:, :2], m.get("uv1", m.get("uv0", z))[:, :2]]).astype("f4")
            self.vao[k] = self.gl.vertex_array(self.prog, [(self.gl.buffer(data.tobytes()), "3f 2f 2f", "pos", "uv", "uv2")], self.gl.buffer(m["index"].tobytes()))
        return self.vao[k]
    def draw(self, frame, has, art, faction=0, runes=(), classes=("NEUTRAL",), gem=None, mark=None, tints=((1, 1, 1),), extra=(), changes={}):
        """`has` are the card's conditions."""
        g, p = self.gl, self.prog; f = self.frames[frame]; self.fbo.use(); self.fbo.clear(0, 0, 0, 0); g.enable(moderngl.DEPTH_TEST); g.disable(moderngl.CULL_FACE); p["view"].value = self.view
        for part in f["parts"]:
            if not has.issuperset(part.get("only", ())): continue
            if part["mesh"] == "school": part = {**part, "mesh": self.d["extra"][frame, "m_spellDescriptionMeshSchool" if "school" in has else "m_spellDescriptionMeshNeutral"]}
            use = part.get("use", ()); tex = part["textures"]; col = part["colors"]; kind = part["paint"]
            first = self.texture(tex[0][0]) if tex[0] and tex[0][0] in self.d["textures"] and "image" in self.d["textures"][tex[0][0]] else self.white; other = first; split = 0.0; st1 = tex[0][1:] if tex[0] else (1, 1, 0, 0)
            second = self.white; st2 = (1, 1, 0, 0); c1 = col[0] if col else (1, 1, 1, 1); c2 = col[1] if len(col) > 1 else (1, 1, 1, 1)
            if "art" in use: first = art; st1 = (1, 1, 0, 0)
            if "class" in use:
                l = self.classes[frame]; n = [CLASSES.index(c) for c in classes]
                if len(n) == 2: first, other, split = self.texture(l[11 + n[0]]), self.texture(l[11 + n[1]]), part["split"]
                else: first = self.texture(l[n[0]])
            if "gem" in use and gem: st1, c1 = gem
            for u in use:
                if u.startswith("rune "): st1 = {"BLOOD": (.5, .5, 0, .5), "FROST": (.5, .5, .5, .5), "UNHOLY": (.5, .5, 0, 0)}[runes[int(u[5:]) - 1]]
            if len(tex) > 1:
                st2 = tex[1][1:]
                if "mark" in use: second = self.texture(mark) if mark else self.white; c2 = c2 if mark else (.5, .5, .5, 0)
                elif tex[1][0] in self.d["textures"]: second = self.texture(tex[1][0])
            if faction and "faction" in part.get("only", ()) and kind != "shadow":
                sw = self.d["prefabs"]["Colors"]["tree"]["parts"][0]["fields"]; m = self.d["materials"][self.d["refs"][sw["factionIconMaterials" if kind == "clear" else "factionBannerMaterials"][faction]]]
                k, s, off = m["textures"]["_MainTex"]; first = other = self.texture(k); st1 = (*s, *off)
            if "class color" in use: c1 = (*tints[0], 1.0); c2 = (*tints[-1], 1.0); split = 1.0 if len(tints) > 1 else 0.0
            vals = dict(rows=[tuple(part["at"][i:i + 4]) for i in (0, 4, 8)], st1=tuple(map(float, st1)), st2=tuple(map(float, st2)), color=tuple(map(float, c1)), color2=tuple(map(float, c2)), paint=PAINT.index(kind), split=split)
            for n, v in vals.items(): p[n].value = v
            for i, (n, t) in enumerate((("first", first), ("other", other), ("second", second))): t.use(i); p[n].value = i
            if kind in ("shadow", "stain"): g.enable(moderngl.BLEND); g.blend_func = moderngl.DST_COLOR, moderngl.ZERO, moderngl.ZERO, moderngl.ONE
            elif kind == "clear": g.enable(moderngl.BLEND); g.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA, moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
            else: g.disable(moderngl.BLEND)
            self.fbo.depth_mask = kind not in ("shadow", "stain", "clear"); m = self.d["meshes"][part["mesh"]]; start, count, _, _ = m["sub"][min(part["piece"], len(m["sub"]) - 1)]
            self.mesh(part["mesh"]).render(moderngl.TRIANGLES, count, first=start // m["wide"]); self.fbo.depth_mask = True
        g.copy_framebuffer(self.flat, self.fbo); return np.frombuffer(self.flat.read(components=4), np.uint8).reshape(self.size[1], self.size[0], 4)[::-1]

def texts(self, frame, strings, has, stroke=None, bolder=.06, px=600):
    """`strings`: {text's name: string}. Draws them over what is there."""
    from lettering import layout, parse, picture
    g, p = self.gl, self.prog
    for name, s in strings.items():
        T = self.frames[frame]["texts"].get(name)
        if not T or not s: continue
        face = self.faces[T["font"]]; lines, fixed = parse(s); em, out = layout(T, face, lines, fixed); st = (stroke or {}).get(name, .075) if "outline" in T else 0
        bent = T.get("mesh"); im, W, H = picture(T, face, out, em, px, st, bolder, 0 if bent else .1)
        t = g.texture((im.shape[1], im.shape[0]), 4, im[::-1].tobytes()); t.build_mipmaps(); t.repeat_x = t.repeat_y = False
        if bent: at, mesh = T["bend"], bent
        else: at, mesh = list(T["at"]), "quad"; at = [x * (W, H, 1, 1)[i % 4] for i, x in enumerate(at)]
        vals = dict(rows=[tuple(at[i:i + 4]) for i in (0, 4, 8)], st1=(1., 1., 0., 0.), st2=(1., 1., 0., 0.), color=(1., 1., 1., 1.), color2=(1., 1., 1., 1.), paint=PAINT.index("clear"), split=0.0)
        for n, v in vals.items(): p[n].value = v
        t.use(0); p["first"].value = 0; g.enable(moderngl.BLEND); g.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA, moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
        g.disable(moderngl.DEPTH_TEST); self.mesh(mesh).render(moderngl.TRIANGLES); g.enable(moderngl.DEPTH_TEST); t.release()
Cards.texts = texts
def shot(self):
    self.gl.copy_framebuffer(self.flat, self.fbo); return np.frombuffer(self.flat.read(components=4), np.uint8).reshape(self.size[1], self.size[0], 4)[::-1]
Cards.shot = shot

GEMS = {"COMMON": ((1, 1, 0, 0), (.6, .6, .6, 1)), "RARE": ((1, 1, .5, 0), (.1, .5, 1, 1)), "EPIC": ((1, 1, 0, .5), (.6, .2, .9, 1)), "LEGENDARY": ((1, 1, .5, .5), (1, .535, 0, 1))}
def about(d, c, tags, golden=False):
    """What a card from HearthstoneJSON has, and what it is drawn with."""
    t = c["type"]; has = {"cost"}; frame = KIND[t]
    if c.get("rarity", "FREE") != "FREE": has.add("gem")
    else: has.add("no gem")
    if tags.get(114): has.add("elite")
    n = len(c.get("races", [])); has |= {1: {"kind"}, 0: set()}.get(n, {"kinds"}) if t in ("MINION", "LOCATION") else set()
    if "attack" in c: has.add("attack")
    if "health" in c or "durability" in c: has.add("health")
    if "armor" in c: has.add("armor")
    for i, tag in enumerate((482, 484, 483, 3457, 3458, 3469)):
        if tags.get(tag): has |= {"faction", i + 1}
    if len(c.get("classes", [])) > 2: has.add("classes")
    if c.get("runeCost") or any(tags.get(x) for x in (2196, 2197, 2198)): has |= {"runes", f"{sum(tags.get(x, 0) for x in (2196, 2197, 2198))} runes"}
    for tag, name in ((1720, "tradeable"), (2785, "forge"), (4354, "prepare")):
        if tags.get(tag): has.add(name)
    return frame, has
