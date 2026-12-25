"""Scratch: draws texts the way the game does."""
import io, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
STEP, ROOM = 0.95, 0.97

class Face:
    def __init__(self, tree):
        self.data = bytes(x & 255 for x in tree["m_FontData"]); size = tree["m_FontSize"]
        self.high, self.up = tree["m_LineSpacing"] / size, tree["m_Ascent"] / size
        self.big = ImageFont.truetype(io.BytesIO(self.data), 1000, layout_engine=ImageFont.Layout.BASIC); self.wide = {}; self.sizes = {}
    def advance(self, ch, at=40):
        if ch == "\u00a0": ch = " "
        if (ch, at) not in self.wide: self.wide[ch, at] = int(self.big.getlength(ch) * at / 1000 + 0.5) / at
        return self.wide[ch, at]
    def width(self, s): return sum(map(self.advance, s))
    def at(self, px):
        px = round(px, 1)
        if px not in self.sizes: self.sizes[px] = ImageFont.truetype(io.BytesIO(self.data), px, layout_engine=ImageFont.Layout.BASIC)
        return self.sizes[px]

def parse(t):
    """([lines of words of (text, bold, slanted)], are the lines fixed)"""
    fixed = t.startswith("[x]"); t = t.replace("[x]", ""); t = re.sub(r"[$#](?=\d)", "", t).replace("_", "\u00a0").replace("&", ""); out, b, i = [], 0, 0
    for line in t.split("\n"):
        ws = [[]]
        for part in re.split(r"(</?[bi]>| )", line):
            if part in ("<b>", "</b>"): b = part == "<b>"
            elif part in ("<i>", "</i>"): i = part == "<i>"
            elif part == " ": ws.append([])
            elif part: ws[-1].append((part, b, i))
        out.append([w for w in ws if w])
    return out, fixed

def layout(T, face, lines, fixed):
    """(the size of a letter, lines of words)"""
    space = face.advance(" "); wide = lambda w: sum(face.width(t) for t, _, _ in w); cut = T.get("cut") and [*T["cut"], T.get("cutAtTop", False)]; em = T["size"]; low = T.get("smallest")
    if T.get("fills"):
        widest = max(sum(map(wide, l)) + space * (len(l) - 1) for l in lines if l); return min(em, T["height"] / (((len(lines) - 1) * T["lines"] + 1) * face.high), T["width"] / widest), lines
    def wrap(w, h, top):
        out = []
        for l in lines:
            now, x, first = [], 0, True
            for word in l:
                room = w * (1 - cut[0]) if cut and (not out if cut[2] and top else not cut[2] and (len(out) + 1) * face.high > h * (1 - cut[1])) else w - (0 if first else space); y = wide(word)
                if now and x + space + y > room: out.append(now); now, x, first = [], 0, False
                x += (space if now else 0) + y; now.append(word)
            out.append(now)
        return out
    while True:
        w, h = T["width"] * T.get("share", 1) / em, T["height"] / em; out = []; fits = True
        if fixed or not T.get("wraps"):
            out = lines
            if low: fits = 0.992 * max(sum(map(wide, l)) + space * (len(l) - 1) for l in lines if l) <= w
        else:
            out = wrap(w, h, False)
            if cut and cut[2] and ((len(out) - 1) * T["lines"] + 1) * face.high > h * (1 - cut[1]): out = wrap(w, h, True)
        if low and T.get("wraps"): fits = fits and ((len(out) - 1) * T["lines"] + 1) * face.high <= h * ROOM
        if not low or fits or em < low * 0.5: return em, out
        em *= STEP

def picture(T, face, lines, em, px, stroke=0.0, bolder=0.06, margin=0.0, extra=1.0):
    """The text on nothing, `px` pixels for a unit: (picture, width, height) in units."""
    W, H = T["width"] + 2 * margin, T["height"] + 2 * margin; k = 2; size = (max(int(W * px * k), 1), max(int(H * px * k), 1)); s = px * k; f = face.at(em * s); space = face.advance(" ") * em
    fill, line = Image.new("L", size), Image.new("L", size); df, dl = ImageDraw.Draw(fill), ImageDraw.Draw(line)
    pitch = face.high * T["lines"] * em; top = H / 2 - ((len(lines) - 1) * pitch + face.high * em) / 2
    for i, l in enumerate(lines):
        x = W / 2 - (sum(face.width(t) for w in l for t, _, _ in w) * em + space * (len(l) - 1)) / 2; y = top + face.up * em + i * pitch
        for w in l:
            for t, b, it in w:
                for ch in t:
                    if it:
                        q = Image.new("L", (int(em * s * 1.8), int(em * s * 1.6))); dq = ImageDraw.Draw(q); oy = int(em * s * 1.2)
                        for dx in ((-bolder / 2, 0, bolder / 2) if b else (0,)): dq.text((em * s * .4 + dx * em * s, oy), ch, 255, font=f, anchor="ls")
                        q = q.transform(q.size, Image.AFFINE, (1, .2, -.2 * oy, 0, 1, 0), Image.BILINEAR); fill.paste(255, (int(x * s - em * s * .4), int(y * s - oy)), q)
                    else:
                        for dx in ((-bolder / 2, 0, bolder / 2) if b else (0,)): df.text(((x + dx * em) * s, y * s), ch, 255, font=f, anchor="ls")
                        if stroke: dl.text((x * s, y * s), ch, 255, font=f, anchor="ls", stroke_width=max(int(stroke * em * s + .5), 1))
                    x += face.advance(ch) * em
            x += space
    a, o = (np.asarray(i).astype(np.float32) / 255 for i in (fill, line)); a = np.clip(a, 0, 1); c = np.array(T["color"][:3]); oc = np.array(T.get("outlineColor", [0, 0, 0, 1])[:3])
    if stroke: al = np.maximum(a, o); rgb = c * a[..., None] + oc * (1 - a[..., None])
    else: al = a; rgb = np.broadcast_to(c, (*a.shape, 3))
    im = np.dstack([rgb, al]); return (im * 255 + .5).astype(np.uint8), W, H
