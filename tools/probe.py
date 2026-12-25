"""Scratch: which parts of the game draw a card."""
import re, sys
from game_files import Game
from game_sounds import Reader
game = Game(); reader = Reader(game)
print("VERSION", game.version, len(game.files))
dlls = [n for n in reader.names if n.lower().endswith(".dll")]
print("DLLS", len(dlls), [d for d in dlls if "Assembly" in d or "Blizzard" in d][:40])
found = {}
for n in dlls:
    if not ("Assembly" in n or "Blizzard" in n or "Hearthstone" in n): continue
    data = game.read(reader.names[n])
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){3,120}\.\x00(?:[a-z]\x00){2,8}:\x00(?:[0-9a-f]\x00){32}", data):
        s = m.group().decode("utf-16-le")
        found.setdefault(s, n)
print("REFS", len(found))
for s in sorted(found):
    if re.match(r"(?i).*(card_|frame|diamond|actor|font|belwe|franklin|gem|golden|premium|signature)", s): print("REF", s, found[s])
