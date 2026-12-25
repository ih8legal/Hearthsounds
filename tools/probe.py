"""Scratch: finds the formulas of the paint programs by comparing with Blizzard's own pictures."""
import io, json, sys
import cv2, numpy as np
from PIL import Image
from collect import load
import frame
from frame import Painter, draw_card
from match import align, get, library, over
d = load(); lib = library()
print("SETS", len(d["sets"]), "TAGS", len(d["tags"]), "OWN", len(d["own_marks"]), list(d["own_marks"].items())[:5], "ODD", d["odd"], "EXTRA", {k: v and d["meshes"].get(v, {}).get("name") for k, v in d["extra"].items()})
# extra pictures: the first texture alone, its alpha, the second texture, its alpha
frame.FRAG.update({"one": "void main() { o = vec4(texture(_MainTex, st(a, _MainTex_ST)).rgb, 1.0); }", "onea": "void main() { o = vec4(vec3(texture(_MainTex, st(a, _MainTex_ST)).a), 1.0); }", "sec": "void main() { o = vec4(texture(_SecondTex, st(b, _SecondTex_ST)).rgb, 1.0); }", "seca": "void main() { o = vec4(vec3(texture(_SecondTex, st(b, _SecondTex_ST)).a), 1.0); }"})
p = Painter(d, (840, 1155))
def picture(prefab, ch, off, force=()):
    p.begin(); draw_card(p, prefab, ch, off=off, force=force); return p.image()
def fit(name, num, cid, prefab, part, i, golden):
    ref = lib[num]; o = over(Image.open(io.BytesIO(get(ref["imageGold" if golden else "image"]))))
    art = np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{cid}.jpg"))).convert("RGBA")); t = p.texture("art " + cid, art)
    port = ("PortraitFrame_mesh", 1 if prefab.startswith(("Ability", "Weapon", "Hero")) else 0)
    base = {port: {"textures": {"_MainTex": t}}}
    off = ["RuneHolder_Mesh", "RuneHolder_Shadow_Mesh", "/Multi_RacePlate_mesh", "/RacePlate_mesh", "Highlight_Card_Plane"]
    mine = over(Image.fromarray(picture(prefab, base, off)))
    best = max((align(mine, o, (s, x, y)) for s in (1.85, 1.9) for x in (35, 62) for y in (99, 112)), key=lambda r: r[0])
    H, W = o.shape[:2]; warp = lambda im: cv2.warpAffine(im, best[1], (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP)
    layers = {}
    for k in ("one", "onea", "sec", "seca"):
        ch = dict(base); q = dict(ch.get((part, i), {})); q["kind"] = k; ch[part, i] = q; layers[k] = warp(over(Image.fromarray(picture(prefab, ch, off)))).astype(float) / 255
    ch = dict(base); ch[part, i] = {**ch.get((part, i), {}), "kind": "plain", "values": {"_Color": (1.0, 0.0, 1.0, 1.0)}, "textures": {"_MainTex": p.texture("white", np.full((4, 4, 4), 255, np.uint8))}}
    m = warp(over(Image.fromarray(picture(prefab, ch, off)))); mask = (m[..., 0] > 250) & (m[..., 1] < 5) & (m[..., 2] > 250); mask = cv2.erode(mask.astype(np.uint8), np.ones((3, 3))) > 0
    print("PART", name, round(best[0], 4), "pixels", int(mask.sum())); return o.astype(float) / 255, layers, mask
def table(x, y, bins=8):
    q = np.quantile(x, np.linspace(0, 1, bins + 1)); return [(round(float(np.median(x[(x >= a) & (x <= b)])), 3), round(float(np.median(y[(x >= a) & (x <= b)])), 3)) for a, b in zip(q[:-1], q[1:]) if ((x >= a) & (x <= b)).sum() > 5]
def solve(name, target, terms, mask):
    A = np.stack([t[mask] for t in terms.values()], 1); y = target[mask]
    w = np.ones(len(y), bool)
    for _ in range(6):
        c, *_ = np.linalg.lstsq(A[w], y[w], rcond=None); r = np.abs(A @ c - y); w = r < max(np.quantile(r, 0.7), 0.01)
    print("SOLVE", name, {k: round(float(v), 3) for k, v in zip(terms, c)}, "left", round(float(np.median(np.abs(A @ c - y))), 4))
for name, num, cid, prefab, part, i, golden in (("mana", 36, "EX1_573", "Ally", "Gem_Mana", 0, 0), ("attack", 36, "EX1_573", "Ally", "Gem_Attack", 0, 0), ("health", 36, "EX1_573", "Ally", "Gem_Health", 0, 0), ("gem", 36, "EX1_573", "Ally", "RarityGem", 0, 0), ("mana gold", 36, "EX1_573", "Ally_Premium", "Gem_Mana", 0, 1), ("attack gold", 36, "EX1_573", "Ally_Premium", "Gem_Attack", 0, 1)):
    o, L, mask = fit(name, num, cid, prefab, part, i, golden)
    for c in range(3): solve(f"{name} {'rgb'[c]}", o[..., c], {"main": L["one"][..., c], "alpha": L["onea"][..., 0], "main*alpha": L["one"][..., c] * L["onea"][..., 0], "1": np.ones(mask.shape)}, mask)
    print("ALPHA", name, table(L["onea"][..., 0][mask], (o[..., 2] - L["one"][..., 2])[mask]), table(L["onea"][..., 0][mask], (o[..., 0] - L["one"][..., 0])[mask]))
for name, num, cid, prefab, part, i, golden in (("ally portrait", 36, "EX1_573", "Ally", "PortraitFrame_mesh", 0, 0), ("spell portrait", 315, "CS2_029", "Ability", "PortraitFrame_mesh", 1, 0), ("weapon portrait", 401, "CS2_106", "Weapon", "PortraitFrame_mesh", 1, 0)):
    o, L, mask = fit(name, num, cid, prefab, part, i, golden)
    r = (o[..., 1] + o[..., 0]) / np.maximum(L["one"][..., 1] + L["one"][..., 0], 0.02); good = mask & (L["one"][..., 1] > 0.15)
    print("SECOND", name, "alpha", np.quantile(L["seca"][..., 0][good], [0, .5, 1]).round(3), table(L["sec"][..., 1][good], r[good], 12))
for name, num, cid, prefab, golden in (("swords gold", 401, "CS2_106", "Weapon_Premium", 1), ("swords", 401, "CS2_106", "Weapon", 0)):
    o, L, mask = fit(name, num, cid, prefab, "Wep_Swords", 0, golden)
    for c in range(3): solve(f"{name} {'rgb'[c]}", o[..., c], {"main": L["one"][..., c], "1": np.ones(mask.shape)}, mask)
