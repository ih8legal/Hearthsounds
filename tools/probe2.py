"""Scratch: what the game knows about cards as a whole."""
import collections, json, sys
from card_links import number, read_manifest, read_tables
from game_files import Game, check, unpack
from game_sounds import Reader
from unity_file import UnityFile
def fields_in(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if "m_PortraitTexturePath" in tree: out[n] = {k: v for k, v in tree.items() if v not in ("", None, 0, [], {}, False) and k not in ("m_GameObject", "m_Script", "m_Enabled")}
    return out
if __name__ == "__main__":
    game = Game(); reader = Reader(game)
    manifest = reader.one("asset_manifest.unity3d")
    for tree in manifest.scripts():
        print("MAP", tree["m_Name"], {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in tree.items() if k not in ("m_GameObject", "m_Script")})
        for k, v in tree.items():
            if isinstance(v, list) and v: print("    ", k, json.dumps(v[0])[:300])
            if isinstance(v, dict) and "keys" in v and v["keys"]: print("    ", k, len(v["keys"]), v["keys"][:3], v["values"][:3])
    cards, where = read_manifest(manifest)
    tables = read_tables(reader.one("dbf.unity3d"))
    mine = {c: n for c, n in cards.items() if c in tables.collectible}
    back = {n: c for c, n in mine.items()}
    count, sample = collections.Counter(), {}
    kinds = collections.Counter(); diamonds = {}
    for _, found in reader.many("Card definitions", set(mine.values()), where, fields_in):
        for n, f in found.items():
            count.update(f.keys())
            for k, v in f.items(): sample.setdefault(k, []).append((back[n], v))
            if any("iamond" in k for k in f): diamonds[back[n]] = {k: v for k, v in f.items() if "iamond" in k}
    for k, v in count.most_common(): print("FIELD", v, k, json.dumps(sample[k][:2])[:260])
    print("DIAMONDS", len(diamonds))
    for c, f in diamonds.items(): print("  D", c, tables.names.get(c), json.dumps(f)[:600])
    names = collections.Counter(n.split("-")[0] + "-" + (n.split("-")[1] if "-" in n else "") for n in reader.names)
    print("FILES", len(reader.names), names.most_common(60))
