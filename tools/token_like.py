"""Scratch: pictures of minions on the board."""
import io, json, pathlib, urllib.request
import numpy as np
from PIL import Image
import game_frames as G
from app_like import Painter
from card_frames import NOWHERE, frame, everything
from game_parts import UV, Lists
BOX = (-1.3, 1.3, -1.45, 1.55)
def make(game, reader, parts, path="/tmp/cache/token-frames.json"):
    g, lists = G.Gatherer(parts), Lists(parts, reader.unity); tree = g.tree(parts.numbered("23b7de16184fa8042bf6b734e7ca4d60", "GameObject"), NOWHERE); tree["below"] = [n for n in tree["below"] if n["name"] == "RootObject"]
    made = frame(tree, g.materials, set(), set())
    for part in made["parts"]:
        part["mesh"] = lists.mesh(part["mesh"], UV)
        for t in part["textures"]:
            if t and t[0] != -1: t[0] = lists.texture(t[0])
    for t in made["texts"].values():
        t["font"] = lists.font(t["font"])
        if "mesh" in t: t["mesh"] = lists.mesh(t["mesh"])
    print("TOKEN", json.dumps(made)[:2500]); d = {"frames": {"TOKEN": {"normal": made}}, "servers": game.servers, "textures": lists.textures, "meshes": lists.meshes, "fonts": lists.fonts, "pieces": lists.pieces, "files": lists.files}; pathlib.Path(path).write_text(json.dumps(d)); return path
class Tokens:
    def __init__(self, path, width=520): self.p = Painter(path, (width, round(width * (BOX[3] - BOX[2]) / (BOX[1] - BOX[0]))), BOX)
    def picture(self, art_id, attack, health, elite=True):
        r = urllib.request.Request(f"https://art.hearthstonejson.com/v1/512x/{art_id}.webp", headers={"User-Agent": "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"}); art = np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(r, timeout=60).read())).convert("RGBA"))[::-1]
        c = {"kind": "TOKEN", "has": {"attack", "health"} | ({"elite"} if elite else set()), "classes": ["NEUTRAL"], "art": self.p.upload(np.ascontiguousarray(art)), "texts": {"attack": str(attack), "health": str(health)}, "rarity": "LEGENDARY"}; self.p.frame(c); self.p.texts(c); return self.p.shot()
