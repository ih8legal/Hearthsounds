"""Scratch: every board with and without the line between its halves."""
import json, pathlib
import numpy as np
from PIL import Image, ImageDraw
import game_frames
from dia import shot
from game_files import Game
def picture(parts, thing): return parts.file(thing[0])._things[thing[1]].read().image.convert("RGBA")
def join(a, first=212, last=252, soft=24, top=57, bottom=443, left=130, right=470):
    a = a[top:bottom, left:right, :3].astype(float); end, closer = first - top, last - first + soft; out = []
    for y in range(len(a) - closer):
        if y < end - soft: out.append(a[y])
        elif y >= end: out.append(a[y + closer])
        else: t = (y - end + soft + 0.5) / soft; t = t * t * (3 - 2 * t); out.append(a[y] * (1 - t) + a[y + closer] * t)
    return np.array(out)
def main():
    game = Game(); found = {}
    real = game_frames.boards_of
    def hooked(parts, rows, sets):
        r = real(parts, rows, sets); found.update(parts=parts, boards=r, sets=sets); return r
    game_frames.boards_of = hooked
    try: game_frames.read_frames(game)
    except Exception as e: print("STOPPED", repr(e)[:200])
    parts = found["parts"]; ims = []; seen = {}
    for of, tex in found["boards"].items():
        if tex in seen: seen[tex].append(of); continue
        seen[tex] = [of]
    print(len(found["boards"]), "sets", len(seen), "boards")
    for tex, sets in seen.items():
        t = parts.tree(tex); print(sets, t.get("m_Name"), t.get("m_Width"), t.get("m_Height"))
        try: im = picture(parts, tex)
        except Exception as e: print("NO PICTURE", repr(e)[:200]); continue
        a = np.asarray(im.convert("RGB")); m = a[:, 130:470].mean((1, 2)); s = np.convolve(m, np.ones(41) / 41, "same"); d = m - s
        rows = [y for y in range(180, 290) if abs(d[y]) > 4]; print("   line", rows[:1], rows[-1:], "darkest", int(np.argmin(d[180:290]) + 180), round(float(d[180:290].min()), 1))
        cell = Image.new("RGB", (300, 175)); x = Image.fromarray(a[57:443, 130:470]).resize((147, 167)); y = Image.fromarray(join(a).astype(np.uint8)); y = y.crop(((340 - 280) // 2, 0, (340 + 280) // 2, 322)).resize((147, 169)); cell.paste(x, (0, 0)); cell.paste(y, (150, 0)); ImageDraw.Draw(cell).text((3, 3), ",".join(sets)[:22], (255, 255, 255)); ims.append(cell)
    sheet = Image.new("RGB", (6 * 304, (len(ims) + 5) // 6 * 178))
    for i, im in enumerate(ims): sheet.paste(im, (i % 6 * 304, i // 6 * 178))
    shot("boards", sheet, 88)
    import urllib.request
    for i in "CORE_DMF_060 CORE_EX1_316 CORE_RLK_063 CORE_RLK_086 CORE_RLK_122 CORE_RLK_506 LEG_RLK_079 LEG_RLK_744 LEG_RLK_753".split():
        for x in (i, i.split("_", 1)[1]):
            try: r = urllib.request.urlopen(urllib.request.Request(f"https://art.hearthstonejson.com/v1/512x/{x}.webp", method="HEAD", headers={"User-Agent": "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"}), timeout=40).status
            except Exception as e: r = repr(e)[:60]
            print("ART", x, r)
