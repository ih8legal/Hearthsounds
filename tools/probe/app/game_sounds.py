#!/usr/bin/env python3
"""List every card's sounds in the current Hearthstone version, and where Blizzard's server keeps each one.

    pip install UnityPy==1.25.4
    python3 tools/game_sounds.py --out game-sounds.json
    python3 tools/game_sounds.py --version

Everything in the list comes from the game's own files. build_index.py makes the app's card list with it.

- cards: for each collectible card with sounds, its moments and their clips. See card_links.py.
- heroes, characters, names: which character a hero is, what characters are called, and the names of
  cards that are in a condition.
- sounds: for each clip's number, [name, header checksum, file, *place]. How a place works is in
  sound_places.py. A clip that can't be fetched on its own only has a name.
- files, headers, servers: the files with sounds as [key, where the pieces start], the Vorbis headers by
  checksum, and where to get the files.

No sound is saved. There are over 2 GB to read, so run it once per game version. CI keeps the list.
"""

import argparse
import base64
import collections
import concurrent.futures
import json
import pathlib
import re
import sys

import vorbis_headers
from card_links import read_definition, read_manifest, read_sound, read_tables
from game_files import Game, check, unpack
from sound_places import PCM_16, VORBIS, find, pieces_start, read_bank, read_bundle, span, take
from unity_file import UnityFile

UNITY_VERSION = re.compile(rb"\d{4}\.\d+\.\d+[abfp]\d+")
AT_ONCE = 16
SOUND_FILE = re.compile(r"([^/]+?)(?:-[0-9a-f]{8})?-audio-\d+\.unity3d$")
# Story fights, Battlegrounds, Mercenaries, pets and background music have no collectible cards.
NOT_CARDS = re.compile(r"mission|adventure|_bgs_|_merc_|_pet_|_box_|^musicexpansion|^heromusic")


class Reader:
    """Opens the game's Unity files, one by one or many at a time."""

    def __init__(self, game):
        self._game = game.open("Windows", "enUS", "Production")
        self._files = {file[0].rsplit("/", 1)[-1]: file for file in game.files}
        self._unity = UNITY_VERSION.search(game.read(self._files["level0"])).group().decode()

    def one(self, name):
        return UnityFile(self._game.read(self._files[name]), self._unity)

    def many(self, what, numbers, where, work, also=lambda name: False):
        """Runs `work` on each file that has things with these numbers. Gives (file, what it returned)."""
        wanted = collections.defaultdict(list, {name: [] for name in self._files if also(name)})
        for number in sorted(numbers):
            if where.get(number) in self._files:
                wanted[where[number]].append(number)
        files = sorted((self._files[name] for name in wanted), key=lambda file: -file[2])
        print(f"{what}: {len(files)} files, {sum(f[2] for f in files) / 1e6:.0f} MB", file=sys.stderr, flush=True)
        with concurrent.futures.ThreadPoolExecutor(8) as net, concurrent.futures.ProcessPoolExecutor() as cpu:
            for i in range(0, len(files), AT_ONCE):
                part = files[i : i + AT_ONCE]
                stored = net.map(self._game.download, part)
                jobs = [(f, s, wanted[f[0].rsplit("/", 1)[-1]], self._unity) for f, s in zip(part, stored)]
                yield from zip(part, cpu.map(work, jobs))


def _read_all(job, read):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    # Some numbers are of things that were taken out of the game.
    return {number: read(things, things.inside[number]) for number in numbers if things.inside.get(number)}


def definitions_in(job):
    return _read_all(job, read_definition)


def prefabs_in(job):
    return _read_all(job, read_sound)


def has_card_sounds(name):
    found = SOUND_FILE.search(name)
    return bool(found) and not NOT_CARDS.search(found.group(1))


def clips_in(job):
    """The sounds in one file: where its pieces start, and {number: [name, checksum, *place] or [name]}."""
    file, stored, _, unity = job
    data = check(file, unpack(stored))
    blocks, files = read_bundle(data)
    first = pieces_start(stored)
    things = UnityFile(data, unity)
    numbers = {place: number for number, place in things.inside.items()}
    out = {}
    for thing in things.places("AudioClip"):
        clip = things.tree(thing)
        at = clip["m_Resource"]
        begins = files.get(at["m_Source"].split("/")[-1])
        place = None
        if first is not None and begins is not None and at["m_Size"]:
            place = find(blocks, begins + at["m_Offset"], at["m_Size"])
        checksum, place = read_back(stored, first, place)
        if thing in numbers:
            out[numbers[thing]] = [clip["m_Name"], checksum, *place] if place else [clip["m_Name"]]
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


def read_game(game):
    reader = Reader(game)
    cards, where = read_manifest(reader.one("asset_manifest.unity3d"))
    tables = read_tables(reader.one("dbf.unity3d"))
    cards = {card: number for card, number in cards.items() if card in tables.collectible}

    definitions, prefabs = {}, {}
    for _, found in reader.many("Card definitions", set(cards.values()), where, definitions_in):
        definitions |= found
    wanted = {prefab for moments in definitions.values() for _, prefab in moments}
    for _, found in reader.many("Sound prefabs", wanted, where, prefabs_in):
        prefabs |= found

    links = {}
    for card, number in cards.items():
        entries = []
        for moment, prefab in definitions.get(number, []):
            music, lines = prefabs.get(prefab, (False, []))
            if lines:
                entries.append(["music" if music else moment, lines])
        if entries:
            links[card] = entries

    lines = [line for entries in links.values() for _, lines in entries for line in lines]
    files, sounds = [], {}
    # Some sounds are played by an animation, which nothing here looks into. build_index.py goes by the
    # names of those, so this also reads the files that no card points to.
    clips = {clip for line in lines for clip in line[0]}
    for file, (first, found) in reader.many("Sounds", clips, where, clips_in, also=has_card_sounds):
        key, start, _ = game.where(file)
        for number, (name, *place) in found.items():
            sounds[number] = [name, place[0], len(files), *place[1:]] if place else [name]
        files.append([key, start + (first or 0)])

    asked = {line[1][2] for line in lines if len(line) > 1 and line[1][1] == "card"}
    return {
        "cards": links,
        "heroes": {card: who for card, who in tables.heroes.items() if card in cards or card in asked},
        "characters": tables.characters,
        "names": {card: tables.names[card] for card in sorted(asked) if card in tables.names},
        "files": files,
        "sounds": sounds,
    }


def add_headers(found, known):
    """Adds the Vorbis headers the sounds need, and drops the place of a sound whose header nobody has."""
    needed = collections.Counter(sound[1] for sound in found["sounds"].values() if len(sound) > 1 and sound[1])
    for checksum in needed.keys() - known.keys():
        print(f"Unknown Vorbis header {checksum}: {needed[checksum]} sounds can't be played")
    for sound in found["sounds"].values():
        if len(sound) > 1 and sound[1] and sound[1] not in known:
            del sound[1:]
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
    found = read_game(game)
    add_headers(found, known)
    placed = sum(1 for sound in found["sounds"].values() if len(sound) > 1)
    if len(found["cards"]) < 5000 or placed < 25000:
        sys.exit(f"Not written: only {len(found['cards'])} cards with sounds and {placed} sounds to fetch")
    head = {"version": game.version, "servers": game.servers}
    part = args.out.with_suffix(".part")
    part.write_text(json.dumps(head | found, ensure_ascii=False, separators=(",", ":")))
    part.replace(args.out)  # so a half-written list never counts as one
    print(f"{len(found['cards'])} cards with sounds in Hearthstone {game.version}")
    print(f"{placed} of {len(found['sounds'])} sounds can be fetched one by one")


if __name__ == "__main__":
    main()
