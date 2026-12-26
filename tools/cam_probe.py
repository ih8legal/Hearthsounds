"""Scratch: the game's cameras and gravity, some tracks' fields, and what additive textures look like."""
import collections, contextlib, io, json, pickle, re, traceback
import numpy as np
import shade_probe
from PIL import Image, ImageDraw
from dia import shot
from diamond_models import Materials
from game_files import Game
from game_parts import Parts
from unity_file import Reader, UnityFile
def cameras(r, g):
    names = [n for n in r.names if re.match(r"(level\d+|globalgamemanagers|sharedassets\d+\.assets)$", n)]; print("LEVELS", names[:60])
    for n in sorted(names):
        if n.startswith("shared"): continue
        try: f = r.one(n)
        except Exception as e: print("NO", n, repr(e)[:80]); continue
        for p, t in f._things.items():
            k = t.type.name
            if k == "PhysicsManager":
                try: print("PHYSICS", n, {a: b for a, b in t.read_typetree().items() if "ravity" in a})
                except Exception as e: print("PHYSICS", n, repr(e)[:100], t.get_raw_data()[:16].hex())
            if k == "Camera":
                try:
                    c = t.read_typetree(); go = c["m_GameObject"]["m_PathID"]; at = f.parts(go, "Transform")[0]
                    chain = []; x = at
                    while x: chain.append((f.tree(x["m_GameObject"]["m_PathID"])["m_Name"], [round(v, 3) for v in x["m_LocalPosition"].values()], [round(v, 4) for v in x["m_LocalRotation"].values()], [round(v, 3) for v in x["m_LocalScale"].values()])); x = f.tree(x["m_Father"]["m_PathID"]) if x["m_Father"]["m_PathID"] else None
                    print("CAMERA", n, "fov", c["field of view"], "ortho", c["orthographic"], c["orthographic size"], "near", c["near clip plane"], "far", c["far clip plane"], chain)
                except Exception as e: print("CAMERA", n, repr(e)[:100])
def main():
    g = Game(); r = Reader(g); cameras(r, g)
    with contextlib.redirect_stdout(io.StringIO()): shade_probe.main()
    d = pickle.load(open("/tmp/shade.pickle", "rb")); parts = Parts(g, r); M = Materials(parts); by = collections.defaultdict(collections.Counter)
    for got in d["drawn"].values():
        for k, mode, m in got: by[d["names"].get(d["sh"].get(m))][m] += 1
    def picture(thing):
        im = parts.file(thing[0])._things[thing[1]].read().image.convert("RGBA"); im.thumbnail((128, 128)); return im
    def cell(im):
        a = np.asarray(im).astype(float) / 255; return Image.fromarray((np.hstack([a[..., :3], np.repeat(a[..., 3:], 3, 2)]) * 255).astype("u1"))
    for name in ("Hero/AddMultiply/AddMultiply", "Hero/AddMultiply/AddMultiplyFXScrolling", "Hero/AddMultiply/AddMultiplyFXWorld", "Hero/AddMultiply/AddMultiplyFXRotation", "Hero/Particle/Particle_TransparentAdditive", "Hero/AddMultiply/AddMultiplyDistortion", "Hero/Particle/Particles_Transparent_ColorAsAlpha", "FX/CommonFX (Multiple UVs)", "Hero/Particle/Particles_Transparent"):
        sheet = Image.new("RGB", (264 * 4, 132 * 6), (90, 40, 90)); i = 0; seen = set()
        for m, n in by[name].most_common(60):
            try:
                q = M[m]; slots = [s for s in ("_MainTex", "_FxTex", "_AddTex", "_SecondTex") if s in q["textures"]]
                key = tuple(q["textures"][s][0] for s in slots)
                if key in seen or i >= 24: continue
                seen.add(key); told = []
                for s in slots:
                    if i >= 24: break
                    im = picture(q["textures"][s][0]); a = np.asarray(im).astype(float) / 255; over = (a[..., :3].max(2) > a[..., 3] + .06).mean(); clear = a[..., 3] < .02
                    told.append((s, "over alpha", round(over, 2), "clear", round(clear.mean(), 2), "color there", round(a[..., :3].max(2)[clear].mean(), 2) if clear.any() else None)); sheet.paste(cell(im), (i % 4 * 264, i // 4 * 132)); i += 1
                print("TEX", name, n, q["tree"]["m_Name"], told, {k: round(v, 2) for k, v in q["floats"].items() if v and k in q["defaults"]})
            except Exception as e: print("ODD", name, repr(e)[:100])
        shot(name.split("/")[-1].replace(" ", "_").replace("(", "").replace(")", ""), sheet, 80)
    T = collections.Counter()
    for n, (name, title, _) in sorted(d["found"].items()):
        thing = parts.numbered(n, "GameObject"); f = parts.file(name)
        for p in f.places("PlayableDirector"):
            t = f.tree(p); asset = parts.follow(name, t["m_PlayableAsset"])
            if not asset or sum(T.values()) > 400: continue
            def read(ref):
                track = parts.follow(asset[0], ref); tree = parts.tree(track) if track else None
                if not tree: return
                about = parts.follow(track[0], tree["m_Script"]); s = parts.tree(about)["m_ClassName"] if about else None
                if s in ("CameraOverlayTrack", "ControlRandomizedTrack", "CameraAmbientColorTrack", "ControlTrack", "CameraShaker2Track", "SoundTimelineTrack", "ActivationTrack") and T[s] < 3:
                    T[s] += 1
                    for c in tree["m_Clips"][:1]:
                        a = parts.follow(track[0], c["m_Asset"]); fields = parts.tree(a) if a else {}
                        print("CLIP", s, title, {k: v for k, v in c.items() if k in ("m_Start", "m_Duration", "m_EaseInDuration", "m_EaseOutDuration", "m_BlendInDuration")}, json.dumps({k: v for k, v in fields.items() if k not in ("m_Script", "m_GameObject", "m_EditorHideFlags", "m_EditorClassIdentifier")}, default=str)[:900], "WRAP", t.get("m_WrapMode"), t.get("m_InitialState"))
                for c in tree.get("m_Children", []): read(c)
            try:
                for tr in parts.tree(asset)["m_Tracks"]: read(tr)
            except Exception as e: print("ODDLINE", repr(e)[:100])
        if all(T[s] >= 3 for s in ("CameraOverlayTrack", "ControlRandomizedTrack", "ControlTrack", "CameraShaker2Track", "SoundTimelineTrack", "ActivationTrack")): break
