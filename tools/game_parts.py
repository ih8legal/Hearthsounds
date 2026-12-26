"""Follows the things in the game's files from one to the next, and lists where the app finds the ones it needs.

A thing is known by the file it is in and its place there. It refers to things in other files by the inner names of
those files, which only the files themselves know. So this opens the start of every file that a file needs.
"""

import collections
import concurrent.futures

from card_frames import rounded
from card_links import read_manifest
from game_art import read_start, textures_in
from game_files import check, unpack
from sound_places import find
from unity_file import UnityFile

# How many bytes a number takes in a mesh, by Unity's number for its kind.
NUMBERS = {0: 4, 1: 2, 2: 1, 3: 1, 4: 2, 5: 2, 6: 1, 7: 1, 8: 2, 9: 2, 10: 4, 11: 4}
# Unity's numbers for the places on textures that a mesh's points can have.
UV, UV2, UV3 = 4, 5, 6

# The kinds that the app can read, where they aren't the usual ones
KINDS = {"holders": (6, 8, 10, 11), "weights": (0, 2), "normal": (0, 1)}
SEVERAL = "holders", "weights"

# Something that a mesh has for each of its points. `ends` is where the last point's bytes end.
Channel = collections.namedtuple("Channel", "start kind each ends")


class Parts:
    """The game's things. A thing is a pair: the name of its file, and its place there."""

    def __init__(self, game, reader):
        self.game, self._reader = game, reader
        manifest = reader.one("asset_manifest.unity3d")
        self.cards, self.where = read_manifest(manifest)
        maps = {tree["m_Name"]: tree for tree in manifest.scripts({"bundle_deps"})}
        names = maps["bundle_deps"]["allBundleNames"]
        self._needs = dict(zip(names, (needs["allDependencies"] for needs in maps["bundle_deps"]["bundles"])))
        self._names = names
        self._files, self._starts, self._inner = {}, {}, {}

    def file(self, name):
        if name not in self._files:
            file = self._reader.names[name]
            self._files[name] = UnityFile(check(file, unpack(self.game.download(file))), self._reader.unity)
        return self._files[name]

    def forget(self, most):
        """Lets go of the files if there are more than that. A thousand of them don't fit into the memory."""
        if len(self._files) > most:
            self._files.clear()

    def start(self, name):
        self._open([name])
        return self._starts[name]

    def _open(self, names):
        """Reads the starts of files, many at a time."""
        new = [name for name in names if name not in self._starts and name in self._reader.names]
        with concurrent.futures.ThreadPoolExecutor(16) as pool:
            for name, start in zip(new, pool.map(lambda n: read_start(self.game, self._reader.names[n]), new)):
                self._starts[name] = start
                self._inner[(start.name if start else self.file(name).name).lower()] = name

    def numbered(self, number, kind=None):
        """The thing with this number, or None if it was taken out of the game. Some numbers are for several things, and
        then `kind` says which one is meant."""
        name = self.where.get(number)
        if name not in self._reader.names:
            return None
        file = self.file(name)
        places = [p for p in file.together.get(number, []) if kind in (None, file.kind(p))]
        return (name, places[-1]) if places else None

    def follow(self, name, reference):
        """What a thing in a file refers to, or None."""
        file, place = reference["m_FileID"], reference["m_PathID"]
        if not place:
            return None
        if not file:
            return name, place
        other = self.beside(name, self.file(name).outside[file - 1])
        return (other, place) if other else None

    def beside(self, name, inner):
        """The name of the file with this inner name, which a file refers to, or None."""
        inner = inner.lower()
        if inner not in self._inner:
            needs = self._needs.get(name, [])
            self._open([self._names[n] if isinstance(n, int) else n for n in needs])
        return self._inner.get(inner)

    def tree(self, thing):
        name, place = thing
        return self.file(name).tree(place)

    def kind(self, thing):
        name, place = thing
        return self.file(name).kind(place)

    def apart(self, thing, where):
        """The bytes of a thing that are kept outside of it. `where` is what the thing says about them."""
        from UnityPy.helpers.ResourceReader import get_resource_data

        file = self.file(thing[0]).assets(thing[1])
        return bytes(get_resource_data(where["path"], file, where["offset"], where["size"]))

    def bytes_at(self, thing, wanted):
        """Where the file has these bytes of a thing, counted from the start of its contents."""
        name, place = thing
        raw, begins = self.file(name).raw(place)
        start = self.start(name)
        return start.files[start.name] + begins + raw.index(len(wanted).to_bytes(4, "little") + wanted) + 4


class Listing:
    """Numbers the files, and the parts of them that the app has to fetch."""

    def __init__(self, parts):
        self._parts, self.files, self.pieces = parts, [], []
        self._numbers = {}

    def _number(self, key, make, rows):
        if key not in self._numbers:
            row = make()
            self._numbers[key] = len(rows)
            rows.append(row)
        return self._numbers[key]

    def file(self, start):
        def make():
            key, begins, _ = self._parts.game.where(start.file)
            return [key, begins + start.first]

        return self._number(("file", start.name), make, self.files)

    def piece(self, name, at, size):
        """The number of the piece with these bytes, and where they are in it. It is made of whole blocks, because the
        app has to fetch those anyway, and often finds the next thing in there too."""
        start = self._parts.start(name)
        inside = [b for b in start.blocks if b.at < at + size and b.at + b.size > at]
        first, last = inside[0], inside[-1]

        def make():
            place = find(start.blocks, first.at, last.at + last.size - first.at)
            if place is None:
                raise ValueError(f"{name} is packed in an unknown way")
            return [self.file(start), *place]

        return self._number(("piece", start.name, first.at, last.at), make, self.pieces), at - first.at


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

    def mesh(self, thing, first=UV):
        """The number of a mesh. `first` says which places it has on the first texture."""
        return -1 if thing == "quad" else self._numbered((*thing, first), self.meshes, self._mesh)

    def _mesh(self, key):
        thing, channels = key[:2], {key[2]: "uv", UV2: "uv2"}
        tree = self._parts.tree(thing)
        layout, count = self.layout(tree), tree["m_VertexData"]["m_VertexCount"]
        each = layout[0].each
        odd = layout[0].kind or any(layout[c].kind > 1 for c in channels if c in layout)
        if odd or any(channel.start >= each for channel in layout.values()):
            raise ValueError(f"the mesh {tree['m_Name']} is stored in an unknown way")
        row = {"points": [*self._listing.piece(thing[0], self._points_at(thing, tree), each * count), count, each]}
        row |= self._triangles(thing, tree)
        for channel, field in channels.items():
            if channel in layout:
                row[field] = [layout[channel].start, NUMBERS[layout[channel].kind]]
        return row

    def model(self, thing, fields):
        """The number of a mesh of a diamond card's model. `fields` has what the app needs to know of its points, with
        Unity's number for each. They are in the row as [start, size of a number, bytes until the same thing of the next
        point], and "points" is [piece, start, size, how many]. A point can have several weights and holders, so these
        say how many at the end."""

        def make(_):
            tree = self._parts.tree(thing)
            layout, data = self.layout(tree), tree["m_VertexData"]
            size = max(channel.ends for channel in layout.values())
            if any(layout[c].kind not in KINDS.get(field, (0, 1, 2)) for field, c in fields.items() if c in layout):
                raise ValueError(f"the mesh {tree['m_Name']} is stored in an unknown way")
            place = self._listing.piece(thing[0], self._points_at(thing, tree), size)
            row = {"points": [*place, size, data["m_VertexCount"]]} | self._triangles(thing, tree)
            for field, channel in fields.items():
                if channel in layout:
                    start, kind, each, _ = layout[channel]
                    row[field] = [start, NUMBERS[kind], each]
                    if field in SEVERAL:
                        row[field].append(data["m_Channels"][channel]["dimension"] & 15)
            return row

        return self._numbered((*thing, *sorted(fields.items())), self.meshes, make)

    @staticmethod
    def layout(tree):
        """{Unity's number for what it is: where it starts, its kind of number, and the bytes until the next one}. What
        belongs together can be in several streams, one after the other."""
        points = tree["m_VertexData"]
        used = {i: c for i, c in enumerate(points["m_Channels"]) if c["dimension"] & 15}
        if tree["m_MeshCompression"] or any(c["format"] not in NUMBERS for c in used.values()):
            raise ValueError(f"the mesh {tree['m_Name']} is stored in an unknown way")
        layout, begins = {}, 0
        for stream in sorted({c["stream"] for c in used.values()}):
            own = {i: c for i, c in used.items() if c["stream"] == stream}
            wide = max(c["offset"] + NUMBERS[c["format"]] * (c["dimension"] & 15) for c in own.values())
            each = (wide + 3) // 4 * 4
            ends = begins + each * points["m_VertexCount"]
            layout |= {i: Channel(begins + c["offset"], c["format"], each, ends) for i, c in own.items()}
            begins = (ends + 15) // 16 * 16
        return layout

    def _points_at(self, thing, tree):
        apart = tree["m_StreamData"]
        if apart["path"]:
            return self._parts.start(thing[0]).files[apart["path"].split("/")[-1]] + apart["offset"]
        return self._parts.bytes_at(thing, bytes(tree["m_VertexData"]["m_DataSize"]))

    def _triangles(self, thing, tree):
        corners, size = bytes(tree["m_IndexBuffer"]), 4 if tree["m_IndexFormat"] else 2
        pieces = tree["m_SubMeshes"]
        if any(piece["topology"] or piece["baseVertex"] for piece in pieces):
            raise ValueError(f"the mesh {tree['m_Name']} isn't made of triangles")
        return {
            "corners": [*self._listing.piece(thing[0], self._parts.bytes_at(thing, corners), len(corners)), size],
            "pieces": [[piece["firstByte"] // size, piece["indexCount"]] for piece in pieces],
        }

    def font(self, thing):
        def make(thing):
            tree = self._parts.tree(thing)
            data = bytes(b & 255 for b in tree["m_FontData"])
            place = self._listing.piece(thing[0], self._parts.bytes_at(thing, data), len(data))
            size = tree["m_FontSize"]
            return [*place, len(data), *rounded([tree["m_LineSpacing"] / size, tree["m_Ascent"] / size])]

        return self._numbered(thing, self.fonts, make)
