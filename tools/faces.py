import base64, io, urllib.request
from PIL import Image, ImageDraw
ids = "EX1_298 EX1_116 NEW1_030 EX1_016 EX1_572 EX1_563 EX1_543 EX1_414 EX1_383 EX1_110 EX1_250 EX1_561 EX1_562 NEW1_038 EX1_573 NEW1_010 EX1_012 EX1_002 LOE_011 CFM_637".split()
S = 200
sheet = Image.new("RGB", (S * 5, S * 4))
for i, c in enumerate(ids):
    r = urllib.request.Request(f"https://art.hearthstonejson.com/v1/512x/{c}.webp", headers={"User-Agent": "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"})
    a = Image.open(io.BytesIO(urllib.request.urlopen(r).read())).convert("RGB")
    a = a.resize((S, S)); ImageDraw.Draw(a).text((4, 4), c, fill="white", stroke_width=2, stroke_fill="black")
    sheet.paste(a, (i % 5 * S, i // 5 * S))
d = io.BytesIO(); sheet.save(d, "JPEG", quality=80); t = base64.b64encode(d.getvalue()).decode()
print("SHOT-BEGIN faces")
for i in range(0, len(t), 2000): print(t[i:i + 2000])
print("SHOT-END")
