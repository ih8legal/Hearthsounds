"""Scratch: letter widths of the two fonts."""
import io, json, string
from PIL import ImageFont, features
from collect import load
d = load(); out = {}
print("FREETYPE", features.version("freetype2"))
for t in d["fonts"].values():
    data = bytes(x & 255 for x in t["m_FontData"]); name = t["m_Name"]
    if name == "Belwe_Outline": continue
    chars = sorted(set(string.printable[:95]) | set("’‘“”–—…éèüöäñ+/\u00a0•"))
    big = ImageFont.truetype(io.BytesIO(data), 1000, layout_engine=ImageFont.Layout.BASIC); f40 = ImageFont.truetype(io.BytesIO(data), 40, layout_engine=ImageFont.Layout.BASIC)
    out[name] = {c: [big.getlength(c), f40.getlength(c), big.getbbox(c, anchor="ls")] for c in chars}
    print("TABLE", name, json.dumps(out[name]))
    print("ABOUT", name, {k: v for k, v in t.items() if k not in ("m_FontData", "m_CharacterRects", "m_KerningValues") and not isinstance(v, (dict,))}, big.getmetrics())
