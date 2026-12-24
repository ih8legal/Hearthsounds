#!/usr/bin/env python3
"""List the sounds in the current Hearthstone version, and where Blizzard's server keeps each one.

    pip install UnityPy==1.25.4
    python3 tools/game_sounds.py --out game-sounds.json
    python3 tools/game_sounds.py --version

build_index.py uses the list for two things:

- The app fetches a sound straight from the game's files, by the place noted here. How a place
  works is in sound_places.py.
- Card data sites link a new set's sounds weeks late, but the sounds' names in the game already
  say which card they belong to.

No sound is saved. The files are over 2 GB to read, so run it once per game version. CI keeps
the list. It holds the game's version, the servers, the files with sounds as [key, where the pieces
start], the Vorbis headers by checksum, and for each sound's name [checksum, file, *place].
"""

import argparse
import base64
import collections
import concurrent.futures
import json
import pathlib
import re
import sys
import warnings

import vorbis_headers
from game_files import Game, check, unpack
from sound_places import PCM_16, VORBIS, find, pieces_start, read_bank, read_bundle, span, take

SOUND_FILE = re.compile(r"([^/]+?)(?:-[0-9a-f]{8})?-audio-\d+\.unity3d$")
# Story fights, Battlegrounds, Mercenaries, pets and background music have no collectible cards.
NOT_CARDS = re.compile(r"mission|adventure|_bgs_|_merc_|_pet_|_box_|^musicexpansion|^heromusic")
UNITY_VERSION = re.compile(rb"\d{4}\.\d+\.\d+[abfp]\d+")
AT_ONCE = 16


def wanted(path):
    found = SOUND_FILE.search(path)
    return bool(found) and not NOT_CARDS.search(found.group(1))


def sounds_in(job):
    """The sounds in one file: where its pieces start, and [(name, header checksum, place or None)]."""
    file, stored, unity = job
    import UnityPy
    import UnityPy.config

    warnings.simplefilter("ignore")
    UnityPy.config.FALLBACK_UNITY_VERSION = unity
    data = check(file, unpack(stored))
    blocks, files = read_bundle(data)
    first = pieces_start(stored)
    out = []
    for thing in UnityPy.load(data).objects:
        if thing.type.name == "AudioClip":
            clip = thing.read()
            begins = files.get(clip.m_Resource.m_Source.split("/")[-1])
            place = None
            if first is not None and begins is not None and clip.m_Resource.m_Size:
                place = find(blocks, begins + clip.m_Resource.m_Offset, clip.m_Resource.m_Size)
            out.append((clip.m_Name, *read_back(stored, first, place)))
    return first, out


def read_back(stored, first, place):
    """Fetches a sound the way the app will: (header checksum, place), or (0, None) if it can't be done."""
    if place:
        start, size = span(place)
        try:
            kind, checksum = read_bank(take(stored[first + start : first + start + size], place))
        except ValueError:
            return 0, None
        if kind == PCM_16 or (kind == VORBIS and checksum):
            return checksum, place
    return 0, None


def list_sounds(game):
    """Reads every file with card sounds, and notes where each sound is."""
    game.open("Windows", "enUS", "Production")
    level = next(f for f in game.files if f[0].endswith("/level0"))
    unity = UNITY_VERSION.search(game.read(level)).group().decode()
    files = [f for f in game.files if wanted(f[0])]
    print(f"Reading {len(files)} files, {sum(f[2] for f in files) / 1e9:.1f} GB", file=sys.stderr)
    bundles, best = [], {}
    with concurrent.futures.ThreadPoolExecutor(8) as net, concurrent.futures.ProcessPoolExecutor() as cpu:
        for i in range(0, len(files), AT_ONCE):
            part = files[i : i + AT_ONCE]
            jobs = [(f, stored, unity) for f, stored in zip(part, net.map(game.download, part))]
            for file, (first, found) in zip(part, cpu.map(sounds_in, jobs)):
                key, start, _ = game.where(file)
                bundles.append([key, start + (first or 0)])
                for name, checksum, place in found:
                    # A few names are in several files. English beats other voices, then the smaller download.
                    rank = (place is None, "_enus" not in file[0], place[1] if place else 0)
                    if name not in best or rank < best[name][0]:
                        best[name] = (rank, [checksum, len(bundles) - 1, *place] if place else None)
    return {"bundles": bundles, "sounds": {name: best[name][1] for name in sorted(best)}}


def add_headers(found, known):
    """Adds the Vorbis headers the sounds need, and drops the place of a sound whose header nobody has."""
    needed = collections.Counter(place[0] for place in found["sounds"].values() if place and place[0])
    for checksum in needed.keys() - known.keys():
        print(f"Unknown Vorbis header {checksum}: {needed[checksum]} sounds can't be played from the game")
    for name, place in found["sounds"].items():
        if place and place[0] and place[0] not in known:
            found["sounds"][name] = None
    kept = sorted(needed.keys() & known.keys())
    found["headers"] = {str(checksum): base64.b64encode(known[checksum]).decode() for checksum in kept}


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
    known = vorbis_headers.download()
    found = list_sounds(game)
    add_headers(found, known)
    sounds = found["sounds"]
    placed = sum(1 for place in sounds.values() if place)
    if placed < 30000:
        sys.exit(f"Not written: only {placed} sounds can be fetched")
    head = {"version": game.version, "servers": game.servers}
    part = args.out.with_suffix(".part")
    part.write_text(json.dumps(head | found, ensure_ascii=False, separators=(",", ":")))
    part.replace(args.out)  # so a half-written list never counts as one
    print(f"{len(sounds)} sounds in Hearthstone {game.version}, {placed} can be fetched one by one")


if __name__ == "__main__":
    main()
