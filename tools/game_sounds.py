#!/usr/bin/env python3
"""List every card's sounds in the current Hearthstone version, and where Blizzard's server keeps each one.

    pip install UnityPy==1.25.4
    python3 tools/game_sounds.py --entrances game-entrances/entrances.json --out game-sounds.json
    python3 tools/game_sounds.py --version

Everything in the list comes from the game's own files. build_index.py makes the app's card list with it.

- cards: for each collectible card with sounds, its moments and their clips. See card_links.py.
- starts: {card: {clip: [seconds, volume]}} for what is heard when a card is played, if it doesn't start
  right away or isn't as loud as it could be.
- casts: {spell: [[clip, seconds, volume, maybe how long]]} for what is heard when it is cast, and when. See
  spell_effects.py.
- entrances: {card: {"voice", "heard"}} for minions that come into play in their own way: after how many
  seconds the card's own sounds begin, and what else is heard, like in casts. entrances.py finds that out.
- landings: the clips that the game plays when a cheap, a dearer and an expensive minion hit the board.
- heroes, characters, names: which character a hero is, what characters are called, and the names of
  cards that are in a condition.
- runes: which runes a card needs. This has nothing to do with sounds, but it is in the same table, and
  HearthstoneJSON leaves it out.
- sounds: for each clip's number, [name, header checksum, file, *place]. How a place works is in
  sound_places.py. A clip that can't be fetched on its own only has a name.
- files, headers, servers: the files with sounds as [key, where the pieces start], the Vorbis headers by
  checksum, and where to get the files.

No sound is saved. There are over 2 GB to read, so run it once per game version. CI keeps the list.
"""

import argparse
import base64
import collections
import json
import pathlib
import sys

import spell_effects
import vorbis_headers
from card_links import match_case, read_definition, read_effect, read_sound, read_starts, read_tables
from game_files import Game, check, unpack
from game_parts import Parts
from sound_places import PCM_16, VORBIS, find, pieces_start, read_bank, read_bundle, span, take
from unity_file import Reader, UnityFile

# FX_MinionSummon_Drop, FX_MinionSummonMedium_Drop and FX_MinionSummonLarge_Drop.
LANDINGS = [
    "2630d970c5e7b3f4ebd2bd88723877ed",
    "e8156a1774bc01842997caafeda10dff",
    "6333c47f94721cf47973194066d58cb7",
]


def _read_all(job, read):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    # Some numbers are of things that were taken out of the game.
    return {number: read(things, things.inside[number]) for number in numbers if things.inside.get(number)}


def definitions_in(job):
    return _read_all(job, lambda file, card: (read_definition(file, card), read_effect(file, card)))


def prefabs_in(job):
    return _read_all(job, lambda file, prefab: (*read_sound(file, prefab), read_starts(file, prefab)))


def clips_in(job):
    """All sounds in one file: where its pieces start, {number: [name, checksum, *place] or [name]}, and
    {number: how many seconds it lasts}."""
    file, stored, _, unity = job
    data = check(file, unpack(stored))
    blocks, files = read_bundle(data)
    first = pieces_start(stored)
    things = UnityFile(data, unity)
    numbers = {place: number for number, place in things.inside.items()}
    out, lengths = {}, {}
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
            lengths[numbers[thing]] = clip["m_Length"]
    return first, out, lengths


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


def music_of(moment):
    """Most music is for when the card is played, and then it is just "music"."""
    return "music" if moment == "play" else f"music {moment}"


def read_game(game, entrances):
    """`entrances` is from entrances.py."""
    reader = Reader(game)
    parts = Parts(game, reader)
    where = parts.where
    tables = read_tables(reader.one("dbf.unity3d"))
    cards = {card: number for card, number in parts.cards.items() if card in tables.collectible}

    definitions, prefabs = {}, {}
    for _, found in reader.many("Card definitions", set(cards.values()), where, definitions_in):
        definitions |= found
    wanted = {prefab for moments, _ in definitions.values() for _, prefab in moments}
    for _, found in reader.many("Sound prefabs", wanted, where, prefabs_in):
        prefabs |= found

    links, starts = {}, {}
    for card, number in cards.items():
        entries, own = [], {}
        for moment, prefab in definitions.get(number, ([], None))[0]:
            music, lines, waits = prefabs.get(prefab, (False, [], {}))
            if lines:
                entries.append([music_of(moment) if music else moment, lines])
            if moment == "play":
                own |= waits
        if entries:
            links[card] = entries
        if own:
            starts[card] = own

    effects = {card: definitions[number][1] for card, number in cards.items() if number in definitions}
    effects = {card: effect for card, effect in effects.items() if effect and card in tables.spells}
    things, roots = spell_effects.load(reader, parts, effects.values())

    lines = [line for entries in links.values() for _, lines in entries for line in lines]
    match_case(lines, tables.names)
    files, sounds, lengths = [], {}, {}
    wanted = {clip for line in lines for clip in line[0]} | {*LANDINGS} | spell_effects.clips_of(things)
    wanted |= {clip for heard in entrances["sounds"].values() for clip, *_ in heard}
    for file, (first, found, lasts) in reader.many("Sounds", wanted, where, clips_in):
        lengths |= lasts
        key, start, _ = game.where(file)
        for number, (name, *place) in found.items():
            sounds[number] = [name, place[0], len(files), *place[1:]] if place else [name]
        files.append([key, start + (first or 0)])

    heard = {effect: spell_effects.cast(things, key, parts.beside, lengths) for effect, key in roots.items()}
    asked = {line[1][2] for line in lines if len(line) > 1 and line[1][1] == "card"}
    return {
        "cards": links,
        "starts": starts,
        "casts": {card: heard[effect] for card, effect in effects.items() if heard.get(effect)},
        "entrances": {
            card: {"voice": entrances["voice"].get(name, 0), "heard": entrances["sounds"].get(name, [])}
            for card, name in entrances["cards"].items()
        },
        "landings": LANDINGS,
        "heroes": {card: who for card, who in tables.heroes.items() if card in cards or card in asked},
        "characters": tables.characters,
        "names": {card: tables.names[card] for card in sorted(asked) if card in tables.names},
        "runes": {card: runes for card, runes in tables.runes.items() if card in cards},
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
    parser.add_argument("--entrances", type=pathlib.Path, help="made by entrances.py")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--out", type=pathlib.Path)
    group.add_argument("--version", action="store_true")
    args = parser.parse_args()
    game = Game()
    if args.version:
        print(game.version)
        return
    known = vorbis_headers.download()
    entrances = json.loads(args.entrances.read_text()) if args.entrances else {"cards": {}, "sounds": {}, "voice": {}}
    found = read_game(game, entrances)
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
