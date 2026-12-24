#!/usr/bin/env python3
"""List the names of the sounds in the current Hearthstone version.

    pip install UnityPy==1.25.4
    python3 tools/game_sounds.py --out game-sounds.json
    python3 tools/game_sounds.py --version

Card data sites link a new set's sounds weeks late, but the sounds' names in the game already say
which card they belong to. build_index.py uses this list to fill those gaps. It saves names only.
The sounds are over 2 GB to download, so run it once per game version. CI keeps the result.
"""

import argparse
import concurrent.futures
import json
import pathlib
import re
import sys
import warnings

from game_files import Game

SOUND_FILE = re.compile(r"([^/]+?)(?:-[0-9a-f]{8})?-audio-\d+\.unity3d$")
# Story fights, Battlegrounds, Mercenaries, pets and background music have no collectible cards.
NOT_CARDS = re.compile(r"mission|adventure|_bgs_|_merc_|_pet_|_box_|^musicexpansion|^heromusic")
UNITY_VERSION = re.compile(rb"\d{4}\.\d+\.\d+[abfp]\d+")
AT_ONCE = 16


def wanted(path):
    found = SOUND_FILE.search(path)
    return bool(found) and not NOT_CARDS.search(found.group(1))


def names_in(job):
    data, unity = job
    import UnityPy
    import UnityPy.config

    warnings.simplefilter("ignore")
    UnityPy.config.FALLBACK_UNITY_VERSION = unity
    return [o.read().m_Name for o in UnityPy.load(data).objects if o.type.name == "AudioClip"]


def list_names(game):
    game.open("Windows", "enUS", "Production")
    level = next(f for f in game.files if f[0].endswith("/level0"))
    unity = UNITY_VERSION.search(game.read(level)).group().decode()
    files = [f for f in game.files if wanted(f[0])]
    print(f"Reading {len(files)} files, {sum(f[2] for f in files) / 1e9:.1f} GB", file=sys.stderr)
    names = set()
    with concurrent.futures.ThreadPoolExecutor(8) as net, concurrent.futures.ProcessPoolExecutor() as cpu:
        for i in range(0, len(files), AT_ONCE):
            data = net.map(game.read, files[i : i + AT_ONCE])
            for found in cpu.map(names_in, [(d, unity) for d in data]):
                names.update(found)
    return sorted(names)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=pathlib.Path)
    group.add_argument("--version", action="store_true")
    args = parser.parse_args()
    game = Game()
    if args.version:
        print(game.version)
        return
    names = list_names(game)
    if len(names) < 30000:
        sys.exit(f"Not written: only {len(names)} sounds found")
    args.out.write_text(json.dumps({"version": game.version, "names": names}, ensure_ascii=False))
    print(f"{len(names)} sounds in Hearthstone {game.version}")


if __name__ == "__main__":
    main()
