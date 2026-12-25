"""Follows the things in the game's files from one to the next, and lists where the app finds the ones it needs.

A thing is known by the file it is in and its place there. It refers to things in other files by the inner names of
those files, which only the files themselves know. So this opens the start of every file that a file needs.
"""

import concurrent.futures

from card_links import read_manifest
from game_art import read_start
from game_files import check, unpack
from sound_places import find
from unity_file import UnityFile

# How many bytes a number takes in a mesh, by Unity's number for its kind.
NUMBERS = {0: 4, 1: 2, 2: 1, 3: 1, 4: 2, 5: 2}
# Where in a mesh's points Unity keeps which places on textures.
CHANNELS = {4: "uv", 5: "uv2"}


class Parts:
    """The game's things. A thing is a pair: the name of its file, and its place there."""

    def __init__(self, game, reader):
        self.game, self._reader = game, reader
        manifest = reader.one("asset_manifest.unity3d")
        self.cards, self._where = read_manifest(manifest)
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

    def numbered(self, number):
        """The thing with this number, or None if it was taken out of the game."""
        name = self._where.get(number)
        place = self.file(name).inside.get(number) if name in self._reader.names else None
        return (name, place) if place else None

    def follow(self, name, reference):
        """What a thing in a file refers to, or None."""
        file, place = reference["m_FileID"], reference["m_PathID"]
        if not place:
            return None
        if not file:
            return name, place
        inner = self.file(name).outside[file - 1].lower()
        if inner not in self._inner:
            needs = self._needs.get(name, [])
            self._open([self._names[n] if isinstance(n, int) else n for n in needs])
        return (self._inner[inner], place) if inner in self._inner else None

    def tree(self, thing):
        name, place = thing
        return self.file(name).tree(place)

    def kind(self, thing):
        name, place = thing
        return self.file(name).kind(place)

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
