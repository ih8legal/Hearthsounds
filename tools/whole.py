"""Scratch: whole cards with everything on them, next to Blizzard's own pictures."""
import base64, collections, io, json, random
import cv2, numpy as np
from PIL import Image
from collect import load
from cards import Cards, about, CLASSES, GEMS
from match import get, library, over
RUNES = ((2196, "BLOOD"), (2197, "FROST"), (2198, "UNHOLY"))
KINDS = {"MECHANICAL": "Mech", "PET": "Beast"}
def shot(name, image, quality=85):
    b = io.BytesIO(); image.convert("RGB").save(b, "JPEG", quality=quality); t = base64.b64encode(b.getvalue()).decode(); print("SHOT-BEGIN", name)
    for i in range(0, len(t), 2000): print(t[i:i + 2000])
    print("SHOT-END", flush=True)
TINT = {"NEUTRAL": (.7, .7, .7), "WARLOCK": (.33, .2, .4), "ROGUE": (.23, .23, .23), "DRUID": (.42, .29, .14), "SHAMAN": (0, .32, .71), "HUNTER": (.26, .54, .18), "MAGE": (.44, .48, .69), "PALADIN": (.71, .49, .2), "PRIEST": (1, 1, 1), "WARRIOR": (.43, .14, .14), "DEMONHUNTER": (.33, .54, .4), "DEATHKNIGHT": (.3, .4, .5)}
STARTS = {(518, 375, False): (1.8918, 63.5, 99.2), (558, 404, False): (1.9, 34.2, 99), (518, 375, True): (1.8386, 62, 112.8)}
class Whole:
    def __init__(self):
        self.d = load(); self.lib = library(); self.C = Cards(self.d)
        self.hsj = {c["dbfId"]: c for c in json.loads(get("https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"))}
        self.left = {}
    def art(self, cid):
        a = np.asarray(Image.open(io.BytesIO(get(f"https://art.hearthstonejson.com/v1/512x/{cid}.jpg"))).convert("RGBA")); t = self.C.gl.texture((a.shape[1], a.shape[0]), 4, a[::-1].tobytes()); t.build_mipmaps(); return t
    def draw(self, c, art, golden=False, text=True, stroke=None, frame=None, bolder=.06):
        d = self.d; tags = d["tags"].get(c["id"], {}); f, has = about(d, c, tags); cl = c.get("classes") or [c.get("cardClass", "NEUTRAL")]
        cl = [x for x in cl if x in CLASSES] or ["NEUTRAL"]; has |= {"school"} if c.get("spellSchool") else {"no school"}
        ref = d["own_marks"].get(c["id"]) or d["marks"].get(d["sets"].get(c["id"])); mark = ref and d["refs"].get(ref)
        f = frame or f + "_Premium" * golden; two = cl if len(cl) < 3 else ["NEUTRAL"]
        im = self.C.draw(f, has, art, max([x for x in has if isinstance(x, int)], default=0), sum(([n] * tags.get(x, 0) for x, n in RUNES), []), two, mark=mark, gem=GEMS.get(c.get("rarity")), tints=[TINT[x] for x in two])
        if not text: return im
        s = {"cost": str(c.get("cost", "")), "attack": str(c.get("attack", "")), "health": str(c.get("durability") or c.get("health", "")), "armor": str(c.get("armor", "")), "name": c["name"], "text": self.words(c)}
        r = [KINDS.get(x, x.title()) for x in c.get("races", [])]
        if len(r) == 1: s["kind"] = r[0]
        elif r: s["kinds"] = "\n".join(r)
        if c.get("spellSchool"): s["kind"] = {"PHYSICAL_COMBAT": "Physical"}.get(c["spellSchool"], c["spellSchool"].title())
        if "health" not in has: s.pop("health")
        self.C.texts(f, s, has, stroke, bolder); return self.C.shot()
    def words(self, c):
        t = c.get("text") or ""
        if "{" in t and "{" not in c.get("collectionText", "{"): t = c["collectionText"]
        return t
    def theirs(self, num, golden=False): return over(Image.open(io.BytesIO(get(self.lib[num]["imageGold" if golden else "image"]))))
    def compare(self, o, im, golden=False):
        s = STARTS[(*o.shape[:2], golden)]; m = np.array([[s[0], 0, s[1]], [0, s[0], s[2]]], np.float32); H, W = o.shape[:2]
        back = cv2.warpAffine(over(Image.fromarray(im)), m, (W, H), flags=cv2.INTER_AREA | cv2.WARP_INVERSE_MAP); return back, np.abs(back.astype(int) - o).max(2)
