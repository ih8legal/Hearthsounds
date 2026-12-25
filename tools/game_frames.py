#!/usr/bin/env python3
"""List how the current Hearthstone version draws whole cards, and where Blizzard's server keeps what that takes.

    pip install UnityPy==1.25.4
    python3 tools/game_frames.py --out game-frames.json

Like game_art.py, this reads the game's own files and saves none of their pictures, models or fonts:

- frames: {kind of card: {"normal": frame, "golden": frame}}. See card_frames.py.
- classes: for each kind of card, its textures by class: {class: [alone, on a card with two classes]}.
- factions, runes, gems: what else depends on the card. [texture, width, height, right, up], and a color for gems.
- ribbons: the color of each class's ribbon on golden cards.
- cards: for each collectible card its "mark", the texture with its set's icon, and its "traits". See card_links.py.
- textures: [file, width, height, format, sideways, up, *place], like in game_art.py.
- meshes: for each mesh its "points": [piece, start, how many, bytes for each], where in a point its texture places
  are ("uv" and maybe "uv2": [start, size of a number]), its "corners": [piece, start, size of a number], and its
  "pieces": [first corner, how many]. A corner is the number of a point, and three corners are a triangle.
  Every point starts with its place, as three numbers of 4 bytes. Mesh -1 is a flat square, 1 wide and 1 high.
- fonts: [piece, start, size, height of a line, how far above the line's bottom a letter stands].
- pieces: [file, *place] with the bytes that meshes and fonts are in. A place works like in sound_places.py.
- files, servers: like in game_art.py.
"""

import argparse
import json
import pathlib

from card_frames import NOWHERE, actor_of, everything, frame, matrix, rounded, texture_of
from card_links import RUNES, number, read_looks
from game_art import textures_in
from game_files import Game
from game_parts import CHANNELS, NUMBERS, Listing, Parts
from game_sounds import Reader

# The game's code names these with their numbers.
PREFABS = {
    "MINION": {"normal": "d00eb0f79080e0749993fe4619e9143d", "golden": "b0f0a4abee3293540830967b829f2bec"},
    "SPELL": {"normal": "3c3f5189f0d0b3745a1c1ca21d41efe0", "golden": "5105f461bc4a48e4c8bf452b93cfd772"},
    "WEAPON": {"normal": "30888a1fdca5c6c43abcc5d9dca55783", "golden": "c7736007f7a350942bbe40e466ac357c"},
    "HERO": {"normal": "a977c49edb5fb5d4c8dee4d2344d1395", "golden": "aca669662daf766449cd351fe4691f8f"},
    "LOCATION": {"normal": "bc312fcf691884a40967dae38d4d8b79", "golden": "7de3ab2e9ed39f84fae0b6376494577b"},
    "SKIN": {"normal": "ed2af57fa6b571741ab047c2c3e0e663"},
}
COLOR_SWITCHER = "b30c8322821f1524d9e08a59e78e2c85"
CLASS_TEXTURES = {
    "MINION": "minionCardTextures",
    "SPELL": "spellCardTextures",
    "WEAPON": "weaponCardTextures",
    "HERO": "heroCardTextures",
    "LOCATION": "locationCardTextures",
}
# In the order of the lists of textures. The first is for cards without a class, and has no version for two classes.
CLASSES = [
    "NEUTRAL",
    "DEATHKNIGHT",
    "DEMONHUNTER",
    "DRUID",
    "HUNTER",
    "MAGE",
    "PALADIN",
    "PRIEST",
    "ROGUE",
    "SHAMAN",
    "WARLOCK",
    "WARRIOR",
]
FACTIONS = ["", "GRIMY_GOONS", "KABAL", "JADE_LOTUS", "ZERG", "TERRAN", "PROTOSS"]
# Where each gem is in the texture, and the color of its light.
GEMS = {
    "COMMON": [[1, 1, 0, 0], [0.6, 0.6, 0.6, 1]],
    "RARE": [[1, 1, 0.5, 0], [0.1, 0.5, 1, 1]],
    "EPIC": [[1, 1, 0, 0.5], [0.6, 0.2, 0.9, 1]],
    "LEGENDARY": [[1, 1, 0.5, 0.5], [1, 0.535, 0, 1]],
}
# These are from Blizzard's own pictures of golden cards. There is none of a death knight's, so that one is a guess.
RIBBONS = {
    "NEUTRAL": [0.7, 0.7, 0.7],
    "DEATHKNIGHT": [0.3, 0.4, 0.5],
    "DEMONHUNTER": [0.33, 0.54, 0.4],
    "DRUID": [0.42, 0.29, 0.14],
    "HUNTER": [0.26, 0.54, 0.18],
    "MAGE": [0.44, 0.48, 0.69],
    "PALADIN": [0.71, 0.49, 0.2],
    "PRIEST": [1, 1, 1],
    "ROGUE": [0.23, 0.23, 0.23],
    "SHAMAN": [0, 0.32, 0.71],
    "WARLOCK": [0.33, 0.2, 0.4],
    "WARRIOR": [0.43, 0.14, 0.14],
}
MARK = "Set1_Icon"
# The class's icon on a hero skin, and the shade behind it. Blizzard's own pictures of these don't have them.
LEFT_OUT = {"HeroClassFramePatch"}
QUAD = ("unity default resources", 10210)  # A flat square that comes with Unity. It isn't in the game's files.


class Gatherer:
    """Reads trees, and remembers the materials they use."""

    def __init__(self, parts):
        self.parts, self.materials = parts, {}

    def tree(self, thing, at=None):
        name, place = thing
        file = self.parts.file(name)
        fields = file.tree(place)
        node = {"name": fields["m_Name"], "active": bool(fields["m_IsActive"]), "ids": {place}, "at": at, "file": name}
        node |= {"drawn": False, "mesh": None, "materials": [], "scripts": [], "below": []}
        for c in (c["component"]["m_PathID"] for c in fields["m_Component"]):
            kind = file.kind(c)
            if kind is None:
                continue
            node["ids"].add(c)
            tree = file.tree(c)
            if kind in ("Transform", "RectTransform"):
                position, rotation, scale = (tree[f"m_Local{f}"].values() for f in ("Position", "Rotation", "Scale"))
                node["at"] = at or matrix([*position], [*rotation], [*scale])
                below = [file.owner(child["m_PathID"]) for child in tree["m_Children"]]
                node["below"] += [self.tree((name, child)) for child in below if child]
            elif kind == "MeshFilter":
                node["mesh"] = self._mesh(name, tree["m_Mesh"])
            elif kind == "MeshRenderer":
                node["drawn"] = bool(tree["m_Enabled"])
                node["materials"] = [self.material(self.parts.follow(name, m)) for m in tree["m_Materials"]]
            elif kind == "MonoBehaviour":
                node["scripts"].append(self._script(name, tree))
        for script, fields in list(node["scripts"]):
            if script == "NestedPrefab":
                self._nest(node, self.parts.numbered(number(fields["m_Prefab"])))
        return node

    def _mesh(self, name, reference):
        found = self.parts.follow(name, reference)
        if found:
            return found
        file, place = reference["m_FileID"], reference["m_PathID"]
        outside = file and self.parts.file(name).outside[file - 1]
        return "quad" if (outside, place) == QUAD else None

    def _script(self, name, fields):
        about = self.parts.follow(name, fields["m_Script"])
        script = self.parts.tree(about)["m_ClassName"] if about else None
        if script == "UberText":
            fields["font"] = self.parts.follow(name, fields["m_Font"])
        return script, fields

    def _nest(self, node, thing):
        """Puts a prefab where another one asks for it. Only its own place doesn't count."""
        if thing:
            inner = self.tree(thing)
            inner["at"] = [0 if i % 4 == 3 else n for i, n in enumerate(inner["at"])]
            node["below"].append(inner)

    def material(self, thing):
        if thing and thing not in self.materials:
            tree = self.parts.tree(thing)
            saved = tree["m_SavedProperties"]
            shader = self.parts.follow(thing[0], tree["m_Shader"])
            slots = {name: slot for name, slot in saved["m_TexEnvs"] if slot["m_Texture"]["m_PathID"]}
            self.materials[thing] = {
                "shader": self.parts.tree(shader)["m_ParsedForm"]["m_Name"] if shader else None,
                "textures": {
                    name: (
                        self.parts.follow(thing[0], s["m_Texture"]),
                        [*s["m_Scale"].values()],
                        [*s["m_Offset"].values()],
                    )
                    for name, s in slots.items()
                },
                "floats": dict(saved["m_Floats"]),
                "colors": {name: [*color.values()] for name, color in saved["m_Colors"]},
            }
        return thing


def with_schools(tree, name, parts):
    """Spells have one of two meshes behind their text, with or without a place for a school of magic."""
    actor = actor_of(tree)
    fields = {"school": "m_spellDescriptionMeshSchool", "no school": "m_spellDescriptionMeshNeutral"}
    meshes = {which: actor.get(field) and parts.follow(name, actor[field]) for which, field in fields.items()}
    if all(meshes.values()):
        place = actor["m_descriptionMesh"]["m_PathID"]
        node = next(node for node in everything(tree) if place in node["ids"])
        for which, mesh in meshes.items():
            node["below"].append(node | {"only": [which], "at": NOWHERE, "mesh": mesh, "scripts": [], "below": []})
        node["mesh"] = None
    return tree


class Lists:
    """The numbered lists of meshes, textures and fonts. A thing gets its number when it is first asked for."""

    def __init__(self, parts, unity):
        self._parts, self._unity, self._listing = parts, unity, Listing(parts)
        self.meshes, self.textures, self.fonts = [], [], []
        self.files, self.pieces = self._listing.files, self._listing.pieces
        self._numbers = {}

    def _numbered(self, thing, rows, make):
        if thing not in self._numbers:
            row = make(thing)
            self._numbers[thing] = len(rows)
            rows.append(row)
        return self._numbers[thing]

    def texture(self, thing):
        def make(thing):
            name, place = thing
            start = self._parts.start(name)
            found, odd = textures_in((start, [place], self._unity))
            if odd:
                raise ValueError(f"the texture {thing} can't be used: {odd}")
            return [self._listing.file(start), *found[place]]

        return self._numbered(thing, self.textures, make)

    def mesh(self, thing):
        return -1 if thing == "quad" else self._numbered(thing, self.meshes, self._mesh)

    def _mesh(self, thing):
        name = thing[0]
        tree = self._parts.tree(thing)
        points, count = tree["m_VertexData"], tree["m_VertexData"]["m_VertexCount"]
        used = {i: c for i, c in enumerate(points["m_Channels"]) if c["dimension"] & 15}
        odd = used[0]["format"] or any(used[c]["format"] > 1 for c in CHANNELS if c in used)
        if tree["m_MeshCompression"] or any(c["stream"] for c in used.values()) or odd:
            raise ValueError(f"the mesh {tree['m_Name']} is stored in an unknown way")
        wide = max(c["offset"] + NUMBERS[c["format"]] * (c["dimension"] & 15) for c in used.values())
        each = (wide + 3) // 4 * 4
        apart = tree["m_StreamData"]
        if apart["path"]:
            begins = self._parts.start(name).files[apart["path"].split("/")[-1]] + apart["offset"]
        else:
            begins = self._parts.bytes_at(thing, bytes(points["m_DataSize"]))
        corners, size = bytes(tree["m_IndexBuffer"]), 4 if tree["m_IndexFormat"] else 2
        pieces = tree["m_SubMeshes"]
        if any(piece["topology"] or piece["baseVertex"] for piece in pieces):
            raise ValueError(f"the mesh {tree['m_Name']} isn't made of triangles")
        row = {
            "points": [*self._listing.piece(name, begins, each * count), count, each],
            "corners": [*self._listing.piece(name, self._parts.bytes_at(thing, corners), len(corners)), size],
            "pieces": [[piece["firstByte"] // size, piece["indexCount"]] for piece in pieces],
        }
        for channel, field in CHANNELS.items():
            if channel in used:
                row[field] = [used[channel]["offset"], NUMBERS[used[channel]["format"]]]
        return row

    def font(self, thing):
        def make(thing):
            tree = self._parts.tree(thing)
            data = bytes(b & 255 for b in tree["m_FontData"])
            place = self._listing.piece(thing[0], self._parts.bytes_at(thing, data), len(data))
            size = tree["m_FontSize"]
            return [*place, len(data), *rounded([tree["m_LineSpacing"] / size, tree["m_Ascent"] / size])]

        return self._numbered(thing, self.fonts, make)


def read_frames(game):
    reader = Reader(game)
    parts = Parts(game, reader)
    gatherer, lists = Gatherer(parts), Lists(parts, reader.unity)

    trees = {}
    for kind, versions in PREFABS.items():
        for version, prefab in versions.items():
            thing = parts.numbered(prefab)
            tree = gatherer.tree(thing, NOWHERE)
            tree["below"] = [node for node in tree["below"] if node["name"] == "RootObject"]
            for root in tree["below"]:
                root["below"] = [node for node in root["below"] if node["name"] not in LEFT_OUT]
            trees[kind, version] = with_schools(tree, thing[0], parts)
    colors = next(fields for _, fields in gatherer.tree(parts.numbered(COLOR_SWITCHER))["scripts"])

    def referred(reference):
        return parts.numbered(number(reference))

    def part_of(material):
        found = texture_of(gatherer.materials[material])
        return [lists.texture(found[0]), *found[1:]]

    classes = {}
    for kind, field in CLASS_TEXTURES.items():
        things = [referred(reference) for reference in colors[field][: 2 * len(CLASSES) - 1]]
        for i, name in enumerate(CLASSES):
            two = things[len(CLASSES) + i - 1] if i else things[0]
            classes.setdefault(kind, {})[name] = [things[i], two]

    # Every kind of card is made as a card without a mark of its own, and that shows this one.
    default = {
        material["textures"]["_SecondTex"][0]
        for material in gatherer.materials.values()
        if "_SecondTex" in material["textures"] and MARK in parts.tree(material["textures"]["_SecondTex"][0])["m_Name"]
    }
    frames = {}
    for (kind, version), tree in trees.items():
        ours = {thing for pair in classes.get(kind, {}).values() for thing in pair}
        made = frame(tree, gatherer.materials, ours, default, around_art=kind == "SPELL")
        for part in made["parts"]:
            part["mesh"] = lists.mesh(part["mesh"])
            for texture in part["textures"]:
                if texture and texture[0] != -1:
                    texture[0] = lists.texture(texture[0])
        for text in made["texts"].values():
            text["font"] = lists.font(text["font"])
            if "mesh" in text:
                text["mesh"] = lists.mesh(text["mesh"])
        frames.setdefault(kind, {})[version] = made

    runes = {}
    for tree in trees.values():
        for node in everything(tree):
            for name, fields in node["scripts"]:
                for rune in fields["m_runeAssetTable"] if name == "Rune" else ():
                    material = gatherer.material(parts.follow(node["file"], rune["m_runeMaterial"]))
                    runes[[*RUNES.values()][rune["m_assetRuneType"] - 1]] = part_of(material)
    factions = {}
    for i, name in enumerate(FACTIONS):
        if name:
            pair = [
                gatherer.material(referred(colors[f][i])) for f in ("factionBannerMaterials", "factionIconMaterials")
            ]
            factions[name] = [part_of(material) for material in pair]
    looks = read_looks(reader.one("dbf.unity3d"))
    marks = {
        reference: referred(reference) for reference in {look["mark"] for look in looks.values() if look.get("mark")}
    }
    cards = {}
    for card, look in looks.items():
        thing = marks.get(look.get("mark"))
        cards[card] = {"mark": lists.texture(thing)} if thing else {}
        if look["traits"]:
            cards[card]["traits"] = look["traits"]
    return {
        "frames": frames,
        "classes": {k: {c: [*map(lists.texture, pair)] for c, pair in v.items()} for k, v in classes.items()},
        "factions": factions,
        "runes": runes,
        "gems": GEMS,
        "ribbons": RIBBONS,
        "cards": cards,
        "textures": lists.textures,
        "meshes": lists.meshes,
        "fonts": lists.fonts,
        "pieces": lists.pieces,
        "files": lists.files,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=pathlib.Path, required=True)
    args = parser.parse_args()
    game = Game()
    found = read_frames(game)
    head = {"version": game.version, "servers": game.servers}
    part = args.out.with_suffix(".part")
    part.write_text(json.dumps(head | found, separators=(",", ":")))
    part.replace(args.out)  # so a half-written list never counts as one
    print(f"{len(found['meshes'])} meshes, {len(found['textures'])} textures and {len(found['pieces'])} pieces")


if __name__ == "__main__":
    main()
