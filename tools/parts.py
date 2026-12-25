"""Scratch: opens the game's files and follows what things refer to, across files."""
import collections, json, struct
from card_links import number, read_manifest
from game_files import Game
from game_sounds import Reader
from sound_places import contents, pieces_start, read_bundle, without_marks, PIECE

class Store:
    def __init__(self):
        self.game = Game(); self.reader = Reader(self.game)
        manifest = self.reader.one("asset_manifest.unity3d")
        self.cards, self.where = read_manifest(manifest)
        maps = {t["m_Name"]: t for t in manifest.scripts()}
        deps = maps["bundle_deps"]
        self.deps = dict(zip(deps["allBundleNames"], deps["bundles"])); self.order = deps["allBundleNames"]
        self.files, self.inner = {}, {}
    def file(self, name):
        if name not in self.files:
            f = self.files[name] = self.reader.one(name)
            self.inner[f.name.lower()] = name
        return self.files[name]
    def by_inner(self, inner, near):
        """The bundle with this inner name, looked for among what `near` needs."""
        inner = inner.lower()
        if inner not in self.inner:
            for d in self.needs(near):
                if d in self.reader.names and d not in self.files and d not in self.inner.values():
                    self.inner.setdefault(self.head(d), d)
                    if inner in self.inner: break
        return self.inner.get(inner)
    def needs(self, name):
        d = self.deps.get(name, {}).get("allDependencies", [])
        return [self.order[x] if isinstance(x, int) else x for x in d]
    def head(self, name):
        file = self.reader.names[name]
        data = self.game.start(file, 400_000)
        first = pieces_start(data, whole=False)
        if first is None: return self.file(name).name.lower()
        blocks, files = read_bundle(without_marks(data[first:]))
        return next(n for n in files if "." not in n).lower()
    def follow(self, name, ref):
        """(bundle, place) for a reference inside a file, or None."""
        f, p = ref["m_FileID"], ref["m_PathID"]
        if not p: return None
        if not f: return name, p
        inner = self.file(name).outside[f - 1]
        other = self.by_inner(inner, name)
        return (other, p) if other else ("?" + inner, p)
    def tree(self, at):
        return self.file(at[0]).tree(at[1])
    def kind(self, at):
        return self.file(at[0]).kind(at[1])
    def by_number(self, n):
        b = self.where[n]; return b, self.file(b).inside[n]
