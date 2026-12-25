"""Scratch: how the voice and the music of a card go together."""
import collections, json
from card_links import read_manifest, read_tables
from game_files import Game
from game_sounds import Reader, definitions_in
from timing import job
game = Game(); reader = Reader(game); cards, where = read_manifest(reader.one("asset_manifest.unity3d")); tables = read_tables(reader.one("dbf.unity3d"))
cards = {c: n for c, n in cards.items() if c in tables.collectible}; defs, pre = {}, {}
for _, f in reader.many("Card definitions", set(cards.values()), where, definitions_in): defs |= f
for _, f in reader.many("Sound prefabs", {p for m in defs.values() for w, p in m if w == "play"}, where, job): pre |= f
stat = collections.Counter(); vols = collections.Counter(); rows = []; fields = collections.Counter()
for c, n in cards.items():
    plays = [pre[p] for w, p in defs.get(n, []) if w == "play" and p in pre]
    for m, l, f in plays:
        for x in f: fields[tuple(x)] += 1
    music = [l for m, l, _ in plays if m and l]; voice = [l for m, l, _ in plays if not m and l]
    if music and voice: rows.append((c, voice, music))
print("BOTH", len(rows))
v0 = collections.Counter((v[0][0][0], v[0][0][1]) for _, v, _ in rows); m0 = collections.Counter((m[0][0][0], m[0][0][1]) for _, _, m in rows)
print("VOICE delay, volume", v0.most_common(30)); print("MUSIC delay, volume", m0.most_common(30))
print("DELAYS voice", sorted(collections.Counter(v[0][0][0] for _, v, _ in rows).items())); print("DELAYS music", sorted(collections.Counter(m[0][0][0] for _, _, m in rows).items()))
print("HOW MANY voices", collections.Counter(len(v) for _, v, _ in rows), "musics", collections.Counter(len(m) for _, _, m in rows))
by = {c: (v, m) for c, v, m in rows}
for c in ("EX1_298", "EX1_562", "TIME_609", "FP1_030", "NEW1_030", "ULD_003", "EDR_000", "TTN_092"): print("CARD", c, tables.names.get(c), str(by.get(c))[:600])
for f, n in fields.most_common(4): print("FIELDS", n, f)
