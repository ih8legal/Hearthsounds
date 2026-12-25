"""Scratch: which parts a card has, from the lists."""
import base64, collections, io, json, random
import cv2, numpy as np
from PIL import Image
from app_like import Painter
from match import get, library, over
CL = "NEUTRAL DEATHKNIGHT DEMONHUNTER DRUID HUNTER MAGE PALADIN PRIEST ROGUE SHAMAN WARLOCK WARRIOR".split()
KINDS = {"MECHANICAL": "Mech", "PET": "Beast", "PHYSICAL_COMBAT": "Physical"}
TINT = {"NEUTRAL": (.7, .7, .7), "WARLOCK": (.33, .2, .4), "ROGUE": (.23, .23, .23), "DRUID": (.42, .29, .14), "SHAMAN": (0, .32, .71), "HUNTER": (.26, .54, .18), "MAGE": (.44, .48, .69), "PALADIN": (.71, .49, .2), "PRIEST": (1, 1, 1), "WARRIOR": (.43, .14, .14), "DEMONHUNTER": (.33, .54, .4), "DEATHKNIGHT": (.3, .4, .5)}
LATER_LEFT = {("DEATHKNIGHT", "HUNTER"), ("DRUID", "HUNTER"), ("DRUID", "PRIEST"), ("HUNTER", "DEMONHUNTER"), ("HUNTER", "MAGE"), ("MAGE", "SHAMAN"), ("MAGE", "WARLOCK"), ("PALADIN", "WARRIOR"), ("PRIEST", "ROGUE"), ("ROGUE", "DEMONHUNTER"), ("MAGE", "WARRIOR")}
STARTS = {(518, 375, False): (1.8918, 63.5, 99.2), (558, 404, False): (1.9, 34.2, 99), (518, 375, True): (1.8386, 62, 112.8)}
def shot(name, image, quality=85):
    b = io.BytesIO(); image.convert("RGB").save(b, "JPEG", quality=quality); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
class Like(Painter):
    def __init__(self, **k):
        super().__init__(**k); self.lib = library(); self.hsj = {c["dbfId"]: c for c in json.loads(get("https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"))}
    def art(self, cid):
        a = np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{cid}.jpg"))).convert("RGBA")); return self.upload(a[::-1])
    def about(self, c, art):
        look = self.d["cards"].get(c["id"], {}); traits = look.get("traits", []); has = {"cost", "gem" if c.get("rarity", "FREE") != "FREE" else "no gem", *traits}; cl = [x for x in (c.get("classes") or [c.get("cardClass", "NEUTRAL")]) if x in CL] or ["NEUTRAL"]
        if len(cl) > 2: has.add("classes"); cl = ["NEUTRAL"]
        if tuple(cl) in LATER_LEFT: cl = cl[::-1]
        faction = next((x for x in traits if x.isupper()), None); t = c.get("text") or ""
        if faction: has.add("faction")
        if "{" in t and "{" not in c.get("collectionText", "{"): t = c["collectionText"]
        r = [KINDS.get(x, x.title()) for x in c.get("races", [])]; s = {"cost": c.get("cost"), "attack": c.get("attack"), "health": c.get("durability") or c.get("health"), "armor": c.get("armor"), "name": c["name"], "text": t}
        runes = sum(([n.title()] * k for n, k in ((x.lower(), (c.get("runeCost") or {}).get(x.lower(), 0)) for x in ("BLOOD", "FROST", "UNHOLY"))), [])
        if runes: has |= {"runes", f"{len(runes)} runes"}
        if len(r) == 1: s["kind"] = r[0]; has.add("kind")
        elif r: s["kinds"] = "\n".join(r); has.add("kinds")
        if c["type"] == "SPELL": has.add("school" if c.get("spellSchool") else "no school")
        if c.get("spellSchool"): s["kind"] = KINDS.get(c["spellSchool"], c["spellSchool"].title())
        for k in ("attack", "health", "armor"):
            if s[k] is not None: has.add(k)
        return {"kind": c["type"], "has": has, "classes": cl, "art": art, "rarity": c.get("rarity"), "mark": look.get("mark"), "faction": faction, "runes": runes, "tints": [TINT[x] for x in cl], "texts": {k: str(v) for k, v in s.items() if v not in (None, "")}}
    def draw(self, c, art, golden=False): a = self.about(c, art); self.frame(a, golden); self.texts(a, golden); return self.shot()
    def theirs(self, num, golden=False): return over(Image.open(io.BytesIO(get(self.lib[num]["imageGold" if golden else "image"]))))
    def compare(self, o, im, golden=False, start=None):
        s = start or STARTS[(*o.shape[:2], golden)]; m = np.array([[s[0], 0, s[1]], [0, s[0], s[2]]], np.float32); H, W = o.shape[:2]
        back = cv2.warpAffine(over(Image.fromarray(im)), m, (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP); return back, np.abs(back.astype(int) - o).max(2)
