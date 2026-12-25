"""Scratch: puts texts on cards the way the game does."""
import io, math, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont

class Font:
    def __init__(self, data):
        self.data = bytes(data); self.cache = {}
        self.big = ImageFont.truetype(io.BytesIO(self.data), 1000); self.wide = {}
    def at(self, px):
        k = round(px * 4) / 4
        if k not in self.cache: self.cache[k] = ImageFont.truetype(io.BytesIO(self.data), k)
        return self.cache[k]
    def advance(self, ch):
        """In shares of the letter size."""
        if ch == "\u00a0": ch = " "
        if ch not in self.wide: self.wide[ch] = self.big.getlength(ch) / 1000
        return self.wide[ch]
    def width(self, s): return sum(map(self.advance, s))

def plain(card):
    """[[(text, bold, italic)]] by fixed line, and whether the lines are fixed."""
    t = card.get("text") or ""
    if "{" in t and "{" not in card.get("collectionText", "{"): t = card["collectionText"]
    fixed = t.startswith("[x]"); t = t.replace("[x]", "")
    t = re.sub(r"[$#](?=\d)", "", t); t = re.sub(r"@.*$", "", t, flags=re.S) if "@" in t and "{" in t else t.replace("@", "0")
    t = t.replace("_", "\u00a0").replace("&", ""); out, b, i = [], 0, 0
    for line in t.split("\n"):
        runs = []
        for part in re.split(r"(</?[bi]>)", line):
            if part == "<b>": b = 1
            elif part == "</b>": b = 0
            elif part == "<i>": i = 1
            elif part == "</i>": i = 0
            elif part: runs.append((part, b, i))
        out.append(runs)
    return out, fixed

def words(line):
    """[[(text, bold)]] a word may change from bold to not bold."""
    out = [[]]
    for t, b, it in line:
        for i, piece in enumerate(re.split(r" ", t)):
            if i: out.append([])
            if piece: out[-1].append((piece, b, it))
    return [w for w in out if w]

def wrap(lines, font, limit, bold=0.0):
    """`limit(i)` gives the room in line i, in letter sizes."""
    out = []; space = font.advance(" ")
    w = lambda word: sum(font.width(t) + bold * len(t) * b for t, b, _ in word)
    for line in lines:
        now, wide = [], 0
        for word in words(line):
            x = w(word)
            if now and wide + space + x > limit(len(out)): out.append(now); now, wide = [], 0
            wide += (space if now else 0) + x; now.append(word)
        out.append(now)
    return out

def mask(lines, font, px, pitch, size, center, bold=0.0, bolder=0.03):
    """How much ink there is, as a picture. Everything is in pixels."""
    k = 3; W, H = size; im = Image.new("L", (W * k, H * k)); dr = ImageDraw.Draw(im); slanted = Image.new("L", (W * k, H * k)); f = font.at(px * k); space = font.advance(" ") * px * k
    asc, desc = f.getmetrics(); top = center[1] * k - pitch * k * len(lines) / 2
    for i, line in enumerate(lines):
        wide = sum(sum((font.width(t) + bold * len(t) * b) for t, b, _ in w) * px * k for w in line) + space * max(len(line) - 1, 0); x = center[0] * k - wide / 2; y = top + pitch * k * (i + 0.5) + (asc - desc) / 2
        for w in line:
            for t, b, it in w:
                for ch in t:
                    if it:
                        s = Image.new("L", (int(px * k * 1.6), int(px * k * 1.6))); q = ImageDraw.Draw(s); oy = int(px * k * 1.2)
                        for dx in ((-bolder * px * k / 2, 0, bolder * px * k / 2) if b else (0,)): q.text((px * k * .3 + dx, oy), ch, 255, font=f, anchor="ls")
                        s = s.transform(s.size, Image.AFFINE, (1, .2, -.2 * oy, 0, 1, 0), Image.BILINEAR); im.paste(255, (int(x - px * k * .3), int(y - oy)), s)
                    else:
                        for dx in ((-bolder * px * k / 2, 0, bolder * px * k / 2) if b else (0,)): dr.text((x + dx, y), ch, 255, font=f, anchor="ls")
                    x += (font.advance(ch) + bold * b) * px * k
            x += space
    return np.asarray(im.resize((W, H), Image.BOX)).astype(np.float32) / 255
