"""Scratch: how a played minion lands."""
from game_files import Game
from game_sounds import Reader
from game_parts import Parts
from look import Look
game = Game(); reader = Reader(game); parts = Parts(game, reader); look = Look(parts)
print("VERSION", game.version)
for title, ref in (("NORMAL", "786da6b44c25c46d39459e873d237292"), ("MEDIUM", "b66403dbb17e349b7a74ccac69286f92"), ("LARGE", "513cb0dd369e94392a07ca635673e08d")):
    print("=====", title); look.show(ref)
look.materials()
