"""Scratch: how exactly the drawing fits Blizzard's own pictures."""
import base64, io, json, sys
import cv2, numpy as np
from PIL import Image
from collect import load
from frame import Painter, draw_card
from match import align, get, library, over
def shot(name, image, quality=88):
    b = io.BytesIO(); image.convert("RGB").save(b, "JPEG", quality=quality); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
d = load(); p = Painter(d, (840, 1155)); lib = library()
CLASSES = "Neutral DK DemonHunter Druid Hunter Mage Paladin Priest Rogue Shaman Warlock Warrior".split()
switch = d["prefabs"]["Colors"]["tree"]["parts"][0]["fields"]
LISTS = {"Ally": "minionCardTextures", "Ability": "spellCardTextures", "Weapon": "weaponCardTextures", "Hero": "heroCardTextures", "Location": "locationCardTextures"}
print("GEMS", {k: v["name"] for k, v in d["textures"].items() if "RarityGem" in v["name"]})
CARDS = [(36, "EX1_573", "Ally", "Druid", 5), (315, "CS2_029", "Ability", "Mage", 2), (401, "CS2_106", "Weapon", "Warrior", 2)]
sheet = []
for num, cid, kind, cls, rarity in CARDS:
    ref = lib[num]; art = np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{cid}.jpg"))).convert("RGBA"))
    for prefab, url in ((kind, ref["image"]), (kind + "_Premium", ref["imageGold"])):
        off = over(Image.open(io.BytesIO(get(url)))); t = p.texture("art " + cid, art)
        ch = {("PortraitFrame_mesh", 1 if kind in ("Ability", "Weapon") else 0): {"textures": {"_MainTex": t}}}
        cls_tex = d["refs"][switch[LISTS[kind]][CLASSES.index(cls)]]
        if prefab == kind:
            for m in d["materials"].values(): pass
            for end, i in (("Mesh", 0), ("PortraitFrame_mesh", 0 if kind != "Ally" else 1), ("RarityGemFrame", 0), ("RarityFrame_mesh", 0), ("Unique_Dragon", 0), ("Description_mesh", 1)) + ((("NameBanner_mesh", 0),) if kind == "Ability" else ()):
                ch[end, i] = {"textures": {"_MainTex": cls_tex}}
        off_parts = ["RuneHolder_Mesh", "RuneHolder_Shadow_Mesh", "/Multi_RacePlate_mesh", "/RacePlate_mesh", "Highlight_Card_Plane"]
        if rarity != 5: off_parts += ["Unique_Dragon", "Unique_Dragon_shadow", "RarityGem"]
        p.begin(); draw_card(p, prefab, ch, force=("Unique_Ally_Dragon", "Unique_Ally_Dragon_Shadow") if rarity == 5 else (), off=off_parts)
        mine = over(Image.fromarray(p.image()))
        best = max((align(mine, off, (s, x, y)) for s in (1.9, 2.05) for x in (40, 80) for y in (60, 110)), key=lambda r: r[0])
        h = align(mine, off, (best[1][0, 0], best[1][0, 2], best[1][1, 2]), cv2.MOTION_HOMOGRAPHY)
        print("FIT", num, prefab, off.shape, round(best[0], 4), np.round(best[1], 4).tolist(), "persp", round(h[0], 4), np.round(h[1], 5).tolist())
        H, W = off.shape[:2]; back = cv2.warpAffine(mine, best[1], (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP)
        diff = np.abs(back.astype(int) - off).clip(0, 255).astype(np.uint8)
        sheet.append(np.hstack([cv2.resize(x, (375, 518)) for x in (off, back, diff)]))
rows = [np.hstack(sheet[i:i + 2]) for i in range(0, len(sheet), 2)]
shot("fit", Image.fromarray(np.vstack(rows)))
