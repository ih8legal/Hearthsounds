#!/usr/bin/env python3
"""Make the small card index that the app reads.

    python3 tools/build_index.py --out app/src/main/assets/index.json
        [--sounds firestone|none] [--game-sounds game-sounds.json]

Cards and art come from HearthstoneJSON. Which sounds belong to a card comes from Firestone's
card file. Cards it has no sounds for yet get theirs from the names in the game itself. The app
never talks to any of them for card data, so a source can be swapped here without touching it.

The list from game_sounds.py also says where the game keeps each sound. With it, the app gets the
sounds from Blizzard's server and only falls back on Firestone's copies.
"""

import argparse
import datetime
import gzip
import json
import pathlib
import re
import sys
import urllib.request

UA = "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"
CARDS_URL = "https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"
FIRESTONE_URL = "https://static.firestoneapp.com/data/cards/cards_enUS.gz.json"
ART = "https://art.hearthstonejson.com/v1/512x/{id}.webp"
VOICE = "https://static.firestoneapp.com/audio/sounds/enUS/"
EFFECTS = "https://static.firestoneapp.com/audio/sounds/common/"
EXT = ".ogg"

SETS_FILE = pathlib.Path(__file__).with_name("sets.json")

GROUPS = ["Sounds", "Emotes", "During a match", "Holidays", "Error messages", "Other lines"]
SOUNDS, EMOTES, MATCH, HOLIDAYS, ERRORS, OTHER = range(6)

# First match wins, so the longer names come before the short ones they contain.
# The text matched is the line's name in capitals with "_" as the only separator.
HERO_LINES = [
    (r"DISABLED", None, None),
    (r"FIREWORKS_RANK_(ONE|TWO|THREE)", HOLIDAYS, "Fireworks"),
    (r"LUNAR", HOLIDAYS, "Lunar New Year"),
    (r"HAPPY_NEW_YEAR", HOLIDAYS, "New Year"),
    (r"WINTERVEIL|HAPPY_HOLIDAYS|FROST_FESTIVAL", HOLIDAYS, "Winter Veil"),
    (r"NOBLEGARDEN", HOLIDAYS, "Noblegarden"),
    (r"HALLOWS_END|HALLOWEEN", HOLIDAYS, "Hallow's End"),
    (r"FIRE_FESTIVAL", HOLIDAYS, "Midsummer"),
    (r"PIRATE_DAY", HOLIDAYS, "Pirates' Day"),
    (r"ERROR_NEED_WEAPON", ERRORS, "Need a weapon"),
    (r"ERROR_NEED_MANA", ERRORS, "Not enough mana"),
    (r"ERROR_MINION_ATTACKED", ERRORS, "Minion already attacked"),
    (r"ERROR_I_ATTACKED", ERRORS, "Already attacked"),
    (r"ERROR_(JUST_PLAYED|SUMMON_SICKNESS)", ERRORS, "Minion not ready"),
    (r"ERROR_HAND_FULL", ERRORS, "Hand is full"),
    (r"ERROR_FULL_MINIONS", ERRORS, "Too many minions"),
    (r"ERROR_STEALTH", ERRORS, "Target is stealthed"),
    (r"ERROR_PLAY", ERRORS, "Can't play that"),
    (r"ERROR_TARGET", ERRORS, "Not a valid target"),
    (r"ERROR_TAUNT", ERRORS, "Taunt in the way"),
    (r"ERROR", ERRORS, "Can't do that"),
    (r"MIRROR_START", MATCH, "Start against the same hero"),
    (r"MIRROR_GREETINGS", MATCH, "Greeting the same hero"),
    (r"GREETINGS_RESPONSE", MATCH, "Answering a greeting"),
    (r"GREETINGS", EMOTES, "Greetings"),
    (r"THANKS", EMOTES, "Thanks"),
    (r"WELL_?PLAYED", EMOTES, "Well played"),
    (r"WOW", EMOTES, "Wow"),
    (r"OOPS", EMOTES, "Oops"),
    (r"SORRY", EMOTES, "Sorry"),
    (r"THREATEN", EMOTES, "Threaten"),
    (r"PICKED", MATCH, "Chosen"),
    (r"LOW_?CARDS", MATCH, "Running low on cards"),
    (r"NO_?CARDS", MATCH, "Out of cards"),
    (r"THINK(ING)?_?\d*", MATCH, "Thinking"),
    (r"(?:^|_)TIMER?(?:_|\d|$)", MATCH, "Running out of time"),
    (r"(?:^|_)START(?:_|\d|$)", MATCH, "Start of the game"),
    (r"CONCEDE", MATCH, "Concede"),
]

# The order lines appear in on a hero's page.
LINE_ORDER = {
    label: i
    for i, label in enumerate(
        ["Greetings", "Thanks", "Well played", "Wow", "Oops", "Sorry", "Threaten"]
        + ["Chosen", "Start of the game", "Start against the same hero", "Greeting the same hero"]
        + ["Answering a greeting", "Thinking", "Running out of time", "Running low on cards"]
        + ["Out of cards", "Concede"]
    )
}


def hero_line(name):
    """(group, label) for a hero's line, or None when it should be left out."""
    text = re.sub(r"[^A-Z0-9]+", "_", name.upper())
    for pattern, group, label in HERO_LINES:
        if re.search(pattern, text):
            return None if label is None else (group, label)
    # Nothing known: use the words after the voice's description, or give up on a bare number.
    tail = re.sub(r"^.*?_(?:MALE|FEMALE|X)_[A-Z0-9]+_", "", text)
    words = [w for w in re.split(r"_+", tail) if w and not w.isdigit() and w not in ("VO", "EMOTE", "HERO", "X")]
    label = " ".join(words).capitalize()
    return (OTHER, label if 2 < len(label) <= 32 else "Extra line")


def _stem(file):
    return file[: -len(EXT)] if file.endswith(EXT) else file


def _is_music(effect, file):
    return "stinger" in effect.lower() or "stinger" in file.lower()


def _is_hero_trigger(file):
    return re.match(r"VO_(HERO_|TRIGGER)", file, re.I) and "TRIGGER" in file.upper()


def _basic(audio, kind, label):
    """Rows for one of a card's own sounds: play, attack or death."""
    voices, layers, music, variants, triggers = [], [], [], [], []
    for effect, entry in (audio.get(f"BASIC_{kind}") or {}).items():
        main = [_stem(f) for f in entry.get("mainSounds") or []]
        random = [_stem(r["sound"]) for r in entry.get("randomSounds") or [] if r.get("sound")]
        for f in main:
            if _is_music(effect, f):
                music.append(f)
            elif _is_hero_trigger(f):
                triggers.append(f)
            elif "underlay" in effect.lower():
                layers.append(f)
            else:
                voices.append(f)
        if "underlay" not in effect.lower():
            variants += [f for f in random if not _is_music(effect, f)]
    rows = []
    if variants:
        rows += [(label, voices + [v] + layers) for v in variants]
    elif voices or layers:
        rows.append((label, voices + layers))
    if kind == "play":
        rows += [("Hero's line", [f]) for f in triggers]
        rows += [("Music", music)] if music else []
    return rows


def card_sounds(audio, is_hero):
    """The rows on a card's page: [{g: group number, l: label, f: files that play together}]."""
    if not audio:
        return []
    rows = []
    for kind, label in (("play", "Play"), ("attack", "Attack"), ("death", "Death")):
        rows += [(SOUNDS, name, files) for name, files in _basic(audio, kind, label)]
    rows.sort(key=lambda r: r[1] == "Music")  # music last; the sort keeps the rest in place
    if is_hero:
        lines = []
        for name, effects in audio.items():
            if name.startswith("BASIC_"):
                continue
            files = []
            for entry in effects.values():
                files += [_stem(f) for f in entry.get("mainSounds") or []]
                files += [_stem(r["sound"]) for r in entry.get("randomSounds") or [] if r.get("sound")]
            where = hero_line(name)
            if where:
                lines += [(where[0], where[1], [f]) for f in files]
        rows += _in_order(lines)
    return _finish(rows)


def _in_order(lines):
    return sorted(lines, key=lambda r: (r[0], LINE_ORDER.get(r[1], 99), r[1] if r[0] != OTHER else ""))


def _finish(rows):
    """Drops repeats and numbers rows that share a name."""
    seen, unique = set(), []
    for group, label, files in rows:
        files = list(dict.fromkeys(files))
        key = (group, label, tuple(files))
        if files and key not in seen:
            seen.add(key)
            unique.append((group, label, files))
    totals, used = {}, {}
    for group, label, _ in unique:
        totals[(group, label)] = totals.get((group, label), 0) + 1
    out = []
    for group, label, files in unique:
        if totals[(group, label)] > 1:
            used[(group, label)] = used.get((group, label), 0) + 1
            label = f"{label} {used[(group, label)]}"
        out.append({"g": group, "l": label, "f": files})
    return out


def names_by_card(names, ids):
    """Sorts the game's sound names by the card id they start with: {id: [names]}."""
    by_lower = {i.lower(): i for i in ids}
    out = {}
    for name in names:
        words = re.sub(r"^VO_", "", name, flags=re.I).lower().split("_")
        for n in range(min(4, len(words) - 1), 0, -1):  # the longest id that fits
            card = by_lower.get("_".join(words[:n]))
            if card:
                out.setdefault(card, []).append(name)
                break
    return out


# The order these rows are shown in for cards that aren't heroes.
NAMED_ROWS = ["Play", "Attack", "Death", "Special line", "Music"]


def named_sounds(names, card_type):
    """Like card_sounds, but from nothing more than the names of a card's sounds."""
    rows, lines, effects = [], [], []
    for name in sorted(names):
        text = re.sub(r"[^A-Z0-9]+", "_", name.upper())
        basic = re.search(r"_(PLAY|ATTACK|DEATH)(?:_?\d+)?$", text)
        if "STINGER" in text or re.search(r"_MUSIC(?:_?\d+)?$", text):
            rows.append((SOUNDS, "Music", [name]))
        elif basic and "_ERROR_" not in text:
            # Under a spell's name these belong to a minion it summons, not to the spell.
            if card_type != "SPELL":
                rows.append((SOUNDS, basic.group(1).capitalize(), [name]))
        elif card_type == "HERO":
            if text.startswith("VO_") and hero_line(name):
                lines.append((*hero_line(name), [name]))
        elif text.startswith("VO_"):
            rows.append((SOUNDS, "Special line", [name]))
        else:
            effects.append((SOUNDS, "Effect", [name]))
    rows.sort(key=lambda r: NAMED_ROWS.index(r[1]))
    # A minion's own sounds are what people look for. Spells and locations only have effects.
    return _finish(rows + _in_order(lines) or effects)


def clean(text):
    """Flavor text without the game's markup."""
    text = re.sub(r"<[^>]+>|\[x\]", "", text or "")
    text = re.sub(r"\s+", " ", text.replace("\\n", " ").replace("\u00a0", " ")).strip()
    return text or None


def linked_sounds(cards):
    return sorted({name for card in cards for row in card.get("sounds", []) for name in row["f"]})


def game_files(game, cards):
    """Where the game keeps these cards' sounds, with a line for each: its name, a tab, the file's number,
    and its place in that file (see sound_places.py). These are plain lines and not JSON so that the app
    can leave them alone until someone opens a card, and so opens faster."""
    places = {name: place for name, place in game["sounds"].items() if place}
    any_case = {name.lower(): place for name, place in places.items()}
    files, headers, lines = {}, {}, []
    for name in linked_sounds(cards):
        place = places.get(name) or any_case.get(name.lower())
        if place:
            checksum, file, *rest = place
            lines.append(f"{name}\t{' '.join(map(str, [files.setdefault(file, len(files)), *rest]))}")
            if checksum:
                headers[str(checksum)] = game["headers"][str(checksum)]
    return {
        "version": game["version"],
        "servers": game["servers"],
        "files": [dict(zip(("key", "start"), game["bundles"][i])) for i in files],
        "headers": headers,
        "sounds": "\n".join(lines),
    }


def in_game(index):
    """How many of the cards' sounds are in the game, and how many there are."""
    return len(index["game"]["sounds"].splitlines()), len(linked_sounds(index["cards"]))


def build(cards, firestone, table, now, year=None, game=None):
    """The whole index. `firestone` maps card id to its entry, or is empty for no sounds.
    `game` is the list from game_sounds.py."""
    ids = {c["id"] for c in cards}
    named = names_by_card(game["sounds"] if game else (), ids)
    out, counts, unknown = [], {}, []
    for c in cards:
        code = c.get("set")
        known = table.get(code)
        if known and known.get("skip"):
            continue
        if code not in table:
            unknown.append(code)
        entry = {
            "id": c["id"],
            "name": c["name"],
            "set": known.get("into", code) if known else code,
            "classes": c.get("classes") or [c.get("cardClass") or "NEUTRAL"],
            "type": c.get("type", "MINION"),
            "rarity": c.get("rarity", "FREE"),
        }
        if "cost" in c and c.get("set") != "HERO_SKINS":
            entry["cost"] = c["cost"]
        for key, value in (("flavor", clean(c.get("flavor"))), ("artist", c.get("artist"))):
            if value:
                entry[key] = value
        if c["id"].startswith("CORE_") and c["id"][5:] in ids:
            entry["copy"] = True
        sounds = card_sounds((firestone.get(c["id"]) or {}).get("audio2"), c.get("type") == "HERO")
        if not sounds:
            sounds = named_sounds(named.get(c["id"], []), entry["type"])
        if sounds:
            entry["sounds"] = sounds
        out.append(entry)
        counts[entry["set"]] = counts.get(entry["set"], 0) + 1

    sets = []
    for code, n in counts.items():
        known = table.get(code)
        if known:
            sets.append({"id": code, "name": known["name"], "year": known["year"], "group": known["group"], "count": n})
        else:
            # A set newer than the table: show it first, under a readable name, until someone adds it.
            sets.append(
                {
                    "id": code,
                    "name": code.replace("_", " ").title(),
                    "year": year or int(now[:4]),
                    "group": "standard",
                    "count": n,
                }
            )
    order = {"standard": 0, "wild": 1, "heroes": 2}
    rank = {code: i for i, code in enumerate(table)}
    sets.sort(key=lambda s: (order[s["group"]], rank.get(s["id"], -1)))
    index = {
        "schema": 1,
        "built": now,
        "art": ART,
        "voice": VOICE,
        "effects": EFFECTS,
        "ext": EXT,
        "groups": GROUPS,
        "sets": sets,
        "cards": out,
    }
    if game:
        index["game"] = game_files(game, out)
    return index, sorted(set(unknown))


def check(index):
    """Problems that mean the index must not replace a good one."""
    problems = []
    if len(index["cards"]) < 5000:
        problems.append(f"only {len(index['cards'])} cards")
    if not any(s["group"] == "standard" for s in index["sets"]):
        problems.append("no Standard sets")
    ids = [c["id"] for c in index["cards"]]
    if len(ids) != len(set(ids)):
        problems.append("the same card twice")
    if any(not c["name"] for c in index["cards"]):
        problems.append("a card with no name")
    if "game" in index:
        placed, linked = in_game(index)
        if placed < linked * 0.9:
            problems.append(f"only {placed} of {linked} sounds found in the game")
    return problems


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=180) as response:
        raw = response.read()
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=pathlib.Path)
    parser.add_argument("--sounds", choices=["firestone", "none"], default="firestone")
    parser.add_argument("--game-sounds", type=pathlib.Path, help="made by game_sounds.py")
    args = parser.parse_args()

    cards = fetch(CARDS_URL)
    firestone = {c["id"]: c for c in fetch(FIRESTONE_URL)} if args.sounds == "firestone" else {}
    table = json.loads(SETS_FILE.read_text())
    game = json.loads(args.game_sounds.read_text()) if args.game_sounds else None
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    index, unknown = build(cards, firestone, table, now, game=game)

    problems = check(index)
    if problems:
        sys.exit("Index not written: " + "; ".join(problems))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")))

    with_sounds = sum(1 for c in index["cards"] if c.get("sounds"))
    rows = sum(len(c.get("sounds", [])) for c in index["cards"])
    print(f"{len(index['cards'])} cards in {len(index['sets'])} sets, {with_sounds} with sounds, {rows} sounds")
    print(f"{args.out.stat().st_size / 1e6:.1f} MB")
    if game:
        print(f"{'%d of %d' % in_game(index)} sound files are in Hearthstone {game['version']}")
    for s in index["sets"][:8]:
        voiced = sum(1 for c in index["cards"] if c["set"] == s["id"] and c.get("sounds"))
        print(f"  {s['name']}: {s['count']} cards, {voiced} with sounds")
    extra = sum(1 for c in index["cards"] for r in c.get("sounds", []) if r["g"] == OTHER)
    print(f"Lines without a known label: {extra}")
    if unknown:
        print("Not in tools/sets.json yet: " + ", ".join(unknown))


if __name__ == "__main__":
    main()
