"""Scratch: first drawing of a golden frame next to Blizzard's own picture."""
import base64, io, json, urllib.request
import numpy as np
from PIL import Image
from collect import load
from frame import Painter, draw_card
UA = "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"
def get(url): return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()
def shot(name, image, quality=88):
    b = io.BytesIO(); image.convert("RGB").save(b, "JPEG", quality=quality); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
d = load(); p = Painter(d)
print("GL", p.gl.info["GL_RENDERER"], p.gl.info["GL_VERSION"], p.gl.version_code)
refs = {c["slug"]: c for n in range(1, 34) for c in json.loads(get(f"https://hearthstone.blizzard.com/en-us/api/cards?locale=en_US&page={n}&pageSize=200&gameMode=constructed"))["cards"]}
CARDS = [("36-cenarius", "EX1_573", "Ally", "Druid", 5), ("315-fireball", "CS2_029", "Ability", "Mage", 2), ("401-fiery-war-axe", "CS2_106", "Weapon", "Warrior", 2)]
def over(im, c=(246, 230, 196)):
    im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, (*c, 255)); bg.alpha_composite(im); return bg
sheet = []
for slug, cid, kind, cls, rarity in CARDS:
    ref = refs[slug]; art = np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{cid}.jpg"))).convert("RGBA"))
    for prefab, url in ((kind, ref["image"]), (kind + "_Premium", ref["imageGold"])):
        off = Image.open(io.BytesIO(get(url))); print("REF", slug, prefab, off.size, off.mode, off.convert("RGBA").getbbox(), off.convert("RGBA").getchannel("A").getbbox())
        t = p.texture("art " + cid, art)
        ch = {("PortraitFrame_mesh", 1 if kind in ("Ability", "Weapon") else 0): {"textures": {"_MainTex": t}}}
        elite = ("Unique_Ally_Dragon", "Unique_Ally_Dragon_Shadow") if rarity == 5 else ()
        p.begin(); jobs = draw_card(p, prefab, ch, force=elite, off=("RuneHolder_Mesh", "RuneHolder_Shadow_Mesh", "/Multi_RacePlate_mesh", "/RacePlate_mesh"))
        mine = Image.fromarray(p.image()); a = mine.getchannel("A").getbbox(); print("MINE", prefab, a, [(q, path.split("/")[-1], i, k) for q, _, path, _, i, _, k, _, _ in jobs])
        sheet += [over(off).resize((400, 400 * off.height // off.width)), over(mine).resize((400, 550))]
H = max(s.height for s in sheet); W = Image.new("RGB", (400 * 6, H * 2), (246, 230, 196))
for i, s in enumerate(sheet): W.paste(s.convert("RGB"), (i % 6 * 400, i // 6 * H))
shot("first", W)
