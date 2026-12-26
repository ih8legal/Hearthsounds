#!/usr/bin/env python3
"""List how the current Hearthstone version draws the golden and signature versions of every card's art.

    pip install UnityPy==1.25.4
    python3 tools/game_art.py --out game-art.json

Like game_sounds.py, this reads the game's own files and saves no pictures, only what the app needs to
fetch and draw them itself:

- cards: for each collectible card its versions, {"golden": look, "signature": look}. See art_looks.py.
- textures: [file, width, height, format, sideways, up, *place]. The format is Unity's number for it.
  Sideways and up say what is next to the texture: 0 for the texture again, 1 for its edge.
  How a place works is in sound_places.py.
- files, servers: the files with textures as [key, where the pieces start], and where to get them.

The textures are in about 900 files with 7 GB. Only the start of each is read, which says what is in it.
"""

import argparse
import collections
import concurrent.futures
import json
import pathlib
import struct
import sys

from art_looks import Material, look
from card_links import number, read_manifest, read_tables
from game_files import Game, check, unpack
from game_sounds import Reader
from sound_places import PIECE, contents, find, pieces_start, read_bundle, without_marks
from unity_file import UnityFile

HEAD = 400_000
VERSIONS = {
    "golden": ("m_GoldenPortraitMaterialPath", "m_GoldenUberShaderAnimationPath", "m_GoldenPortraitTexturePath"),
    "signature": (
        "m_SignaturePortraitMaterialPath",
        "m_SignatureUberShaderAnimationPath",
        "m_SignaturePortraitTexturePath",
    ),
}
NORMAL = "m_PortraitTexturePath"
# The formats that the app can read, as the size of a block's side and the bytes in a block. RGB, RGBA, DXT1, DXT5.
FORMATS = {3: (1, 3), 4: (1, 4), 10: (4, 8), 12: (4, 16)}
LARGEST = 1024  # A texture has smaller copies of itself behind it. No phone needs a larger one than this.

Start = collections.namedtuple("Start", "file first blocks files name inside")


def definitions_in(job):
    """The numbers of each card's art files."""
    fields = {NORMAL, *(field for fields in VERSIONS.values() for field in fields)}
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if NORMAL in tree:
                out[n] = {field: number(tree[field]) for field in fields if number(tree.get(field))}
    return out


def trees_in(job):
    """The fields of materials and animations, and the inner names of the files they refer to."""
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    return {n: (things.tree(things.inside[n]), [things.name, *things.outside]) for n in numbers if things.inside.get(n)}


def bytes_in(kind, width, height):
    side, size = FORMATS[kind]
    return size * -(-width // side) * -(-height // side)


def read_start(game, file):
    """The layout of a bundle and its list of contents, without the bulk of the file."""
    data = game.start(file, HEAD)
    first = pieces_start(data, whole=False)
    if first is None:
        return None
    plain = without_marks(data[first:])
    blocks, files = read_bundle(plain)
    name = next(name for name in files if "." not in name)
    end = min((at for at in files.values() if at > files[name]), default=blocks[-1].at + blocks[-1].size)
    needed = max(block.start + block.stored for block in blocks if block.at < end)
    if needed > len(plain):
        plain = without_marks(game.start(file, first + needed + needed // PIECE + 1)[first:])
    return Start(file, first, blocks, files, name, contents(plain, blocks, files[name], end - files[name]))


def textures_in(job):
    """{number or place: [width, height, format, sideways, up, *place]} for the textures asked for in one file, and
    the ones the app couldn't use."""
    start, wanted, unity = job
    things = UnityFile(start.inside, unity)
    out, odd = {}, collections.Counter()
    for asked in wanted:
        place = things.inside.get(asked) if isinstance(asked, str) else asked
        if not place or things.kind(place) != "Texture2D":
            continue
        texture = things.tree(place)
        width, height, kind = texture["m_Width"], texture["m_Height"], texture["m_TextureFormat"]
        where = texture["m_StreamData"]
        begins = start.files.get(where["path"].split("/")[-1])
        if not where["path"]:  # Small ones can be right there.
            pixels = bytes(texture["image data"])
            raw, there = things.raw(place)
            begins = start.files[start.name] + there + raw.index(struct.pack("<I", len(pixels)) + pixels) + 4
            where = {"offset": 0, "size": len(pixels)}
        if kind not in FORMATS or begins is None:
            odd[f"format {kind}" if kind not in FORMATS else "in an unknown file"] += 1
            continue
        at, size = where["offset"], bytes_in(kind, width, height)
        for _ in range(1, texture["m_MipCount"]):
            if max(width, height) <= LARGEST:
                break
            at, width, height = at + size, max(width // 2, 1), max(height // 2, 1)
            size = bytes_in(kind, width, height)
        whole = at + size <= where["offset"] + where["size"]
        found = find(start.blocks, begins + at, size) if whole else None
        if found:
            edges = texture["m_TextureSettings"]
            out[asked] = [width, height, kind, edges["m_WrapU"], edges["m_WrapV"], *found]
        else:
            odd["packed in an unknown way"] += 1
    return out, odd


def read_art(game):
    reader = Reader(game)
    cards, where = read_manifest(reader.one("asset_manifest.unity3d"))
    collectible = read_tables(reader.one("dbf.unity3d")).collectible
    cards = {card: n for card, n in cards.items() if card in collectible}

    definitions, trees = {}, {}
    for _, found in reader.many("Card definitions", set(cards.values()), where, definitions_in):
        definitions |= found
    wanted = {
        art[field]
        for art in definitions.values()
        for fields in VERSIONS.values()
        for field in fields[:2]
        if field in art
    }
    for _, found in reader.many("Looks", wanted, where, trees_in):
        trees |= found
    programs = {tree["m_Shader"]["m_PathID"] for tree, _ in trees.values() if "m_Shader" in tree}
    shaders = {}
    for things in (reader.one(name) for name in reader.names if "-shader-" in name):
        for place in programs.intersection(things.places("Shader")):
            shaders[place] = things.tree(place)["m_ParsedForm"]["m_Name"]

    # Materials call a texture by its place in a file with an inner name. Only the files themselves know that name.
    with concurrent.futures.ThreadPoolExecutor(16) as pool:
        files = [file for name, file in reader.names.items() if "-texture-" in name]
        starts = [start for start in pool.map(lambda file: read_start(game, file), files) if start]
    print(f"Textures: {len(starts)} of {len(files)} files opened", file=sys.stderr, flush=True)
    by_name = {start.name: start for start in starts}
    by_file = {start.file[0].rsplit("/", 1)[-1]: start for start in starts}

    def address(reference, names):
        """Where a texture is, as (inner name of the file, its number or place there), or None."""
        if isinstance(reference, str):
            start = by_file.get(where.get(reference))
            return start and (start.name, reference)
        file, place = reference or (0, 0)
        return (names[file], place) if place and names[file] in by_name else None

    asked = collections.defaultdict(set)
    looks = []
    for card, n in cards.items():
        art = definitions.get(n, {})
        for version, (material, animation, picture) in VERSIONS.items():
            if art.get(material) not in trees:
                continue
            tree, names = trees[art[material]]
            moves = trees.get(art.get(animation), (None,))[0]
            made = Material(tree, moves, shaders.get(tree["m_Shader"]["m_PathID"]))
            main = next((a for a in (art.get(picture), art.get(NORMAL)) if where.get(a) in by_file), None)
            looks.append((card, version, made, names, main))

            def note(reference, names=names):
                found = address(reference, names)
                if found:
                    asked[found[0]].add(found[1])
                return found

            look(made, note, main)

    textures, odd = {}, collections.Counter()
    with concurrent.futures.ProcessPoolExecutor() as cpu:
        jobs = [(by_name[name], places, reader.unity) for name, places in asked.items()]
        for (start, *_), (found, strange) in zip(jobs, cpu.map(textures_in, jobs)):
            odd += strange
            for which, about in found.items():
                textures[start.name, which] = (start, about)
    if odd:
        print("Textures left out: " + ", ".join(f"{n} {why}" for why, n in odd.items()))

    out, files, listed, numbers = {}, [], [], {}

    def listing(texture):
        """A texture's number in the list."""
        if texture not in textures:
            return None
        if texture not in numbers:
            start, about = textures[texture]
            if start.name not in numbers:
                key, begins, _ = game.where(start.file)
                numbers[start.name] = len(files)
                files.append([key, begins + start.first])
            numbers[texture] = len(listed)
            listed.append([numbers[start.name], *about])
        return numbers[texture]

    for card, version, made, names, main in looks:
        found = look(made, lambda reference, names=names: listing(address(reference, names)), main)
        if found:
            out.setdefault(card, {})[version] = found
    return {"cards": out, "textures": listed, "files": files}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=pathlib.Path, required=True)
    args = parser.parse_args()
    game = Game()
    found = read_art(game)
    count = collections.Counter(version for versions in found["cards"].values() for version in versions)
    if count["golden"] < 5000 or count["signature"] < 300:
        sys.exit(f"Not written: only {count['golden']} golden and {count['signature']} signature cards")
    head = {"version": game.version, "servers": game.servers}
    part = args.out.with_suffix(".part")
    part.write_text(json.dumps(head | found, separators=(",", ":")))
    part.replace(args.out)  # so a half-written list never counts as one
    print(f"{count['golden']} golden and {count['signature']} signature cards in Hearthstone {game.version}")
    print(f"{len(found['textures'])} textures in {len(found['files'])} files")


if __name__ == "__main__":
    main()
