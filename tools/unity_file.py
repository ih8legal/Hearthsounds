"""Opens the game's Unity files. It needs UnityPy, so only the job that reads the game can use it."""

import collections
import concurrent.futures
import re
import sys
import warnings

UNITY_VERSION = re.compile(rb"\d{4}\.\d+\.\d+[abfp]\d+")
AT_ONCE = 16


class Reader:
    """Opens the game's Unity files, one by one or many at a time."""

    def __init__(self, game):
        self._game = game.open("Windows", "enUS", "Production")
        self.names = {file[0].rsplit("/", 1)[-1]: file for file in game.files}
        self.unity = UNITY_VERSION.search(game.read(self.names["level0"])).group().decode()

    def one(self, name):
        return UnityFile(self._game.read(self.names[name]), self.unity)

    def many(self, what, numbers, where, work):
        """Runs `work` on each file that has things with these numbers. Gives (file, what it returned)."""
        wanted = collections.defaultdict(list)
        for number in sorted(numbers):
            if where.get(number) in self.names:
                wanted[where[number]].append(number)
        files = sorted((self.names[name] for name in wanted), key=lambda file: -file[2])
        print(f"{what}: {len(files)} files, {sum(f[2] for f in files) / 1e6:.0f} MB", file=sys.stderr, flush=True)
        with concurrent.futures.ThreadPoolExecutor(8) as net, concurrent.futures.ProcessPoolExecutor() as cpu:
            for i in range(0, len(files), AT_ONCE):
                part = files[i : i + AT_ONCE]
                stored = net.map(self._game.download, part)
                jobs = [(f, s, wanted[f[0].rsplit("/", 1)[-1]], self.unity) for f, s in zip(part, stored)]
                yield from zip(part, cpu.map(work, jobs))


class UnityFile:
    """What is inside one file. Its things are known by their place in the file."""

    def __init__(self, data, unity):
        import UnityPy
        import UnityPy.config

        warnings.simplefilter("ignore")
        UnityPy.config.FALLBACK_UNITY_VERSION = unity
        self._things = {}
        self.name, self.outside = None, []  # its inner name, and those of the files it refers to, in their order
        self.inside = {}  # the number the rest of the game knows a thing by -> its place in this file
        self.together = {}  # the same, but some numbers are for several things
        for thing in UnityPy.load(data).objects:
            self._things[thing.path_id] = thing
            if not self.name:
                self.name = thing.assets_file.name
                self.outside = [file.path.split("/")[-1] for file in thing.assets_file.externals]
            if thing.type.name == "AssetBundle":
                entries = thing.read_typetree()["m_Container"]
                self.inside = {number: entry["asset"]["m_PathID"] for number, entry in entries}
                for number, entry in entries:
                    self.together.setdefault(number, []).append(entry["asset"]["m_PathID"])

    def tree(self, place):
        """A thing's fields."""
        return self._things[place].read_typetree()

    def raw(self, place):
        """A thing's bytes, and where they start in the file."""
        thing = self._things[place]
        return thing.get_raw_data(), thing.byte_start

    def assets(self, place):
        """What UnityPy needs to find the bytes that a thing keeps in another file."""
        return self._things[place].assets_file

    def places(self, kind):
        return [place for place, thing in self._things.items() if thing.type.name == kind]

    def scripts(self, names=None):
        """The fields of the file's scripts, or only of the ones with these names."""
        for place in self.places("MonoBehaviour"):
            if names is None or self._things[place].peek_name() in names:
                yield self.tree(place)

    def kind(self, place):
        """What a place holds, such as "Texture2D", or None."""
        return self._things[place].type.name if place in self._things else None

    def _components(self, place):
        if self.kind(place) != "GameObject":
            return []
        return [c["component"]["m_PathID"] for c in self.tree(place)["m_Component"]]

    def parts(self, place, kind="MonoBehaviour"):
        """The fields of the scripts on a thing, or of its other components of one kind."""
        return [self.tree(c) for c in self._components(place) if self.kind(c) == kind]

    def children(self, place):
        """The things below a thing."""
        out = []
        for c in self._components(place):
            if self.kind(c) in ("Transform", "RectTransform"):
                below = [child["m_PathID"] for child in self.tree(c)["m_Children"]]
                out += [self.owner(child) for child in below if self.kind(child)]
        return out

    def owner(self, place):
        """The thing that a component is on."""
        return self.tree(place)["m_GameObject"]["m_PathID"] if self.kind(place) else None
