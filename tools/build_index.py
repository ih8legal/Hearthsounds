#!/usr/bin/env python3
"""Make the small card index that the app reads.

    python3 tools/build_index.py --game-sounds game-sounds.json --game-art game-art.json \\
        --game-frames game-frames.json --game-models game-models.json --game-entrances game-entrances \\
        --out app/src/main/assets/index.json

Cards and their normal art come from HearthstoneJSON. Which sounds a card has, how its golden and signature
art, the whole card and the model on its diamond version are drawn, how the best minions come into play, and
where Blizzard's server keeps all that comes from the game itself, in the lists from game_sounds.py,
game_art.py, game_frames.py, diamond_models.py and entrances.py. The app only ever reads what this makes, so
a source can be swapped here without touching it.

Next to the index it makes a folder "art", with a file for each set that says how to draw its golden and
signature art, one for whole cards and one for the models. The folder "entrances" has a file for each way to
come into play. The app only gets the ones it needs.
"""

import argparse
import collections
import datetime
import gzip
import hashlib
import json
import pathlib
import re
import shutil
import sys
import urllib.request

UA = "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"
CARDS_URL = "https://api.hearthstonejson.com/v1/latest/enUS/cards.collectible.json"
ART = "https://art.hearthstonejson.com/v1/512x/{id}.webp"

SETS_FILE = pathlib.Path(__file__).with_name("sets.json")

# The number of the index's layout. It goes up when apps made for the old layout can't read the new one, or
# when apps need something that older lists don't have.
SCHEMA = 6

# The names of the files for whole cards and for the models on diamond cards. The others are named after sets.
FRAMES, MODELS = "frames", "diamonds"
DIAMOND = "diamond"

GROUPS = [
    "Sounds",
    "What heroes say",
    "Emotes",
    "During a match",
    "When playing certain cards",
    "Holidays",
    "Error messages",
]
SOUNDS, HEROES, EMOTES, MATCH, CARDS, HOLIDAYS, ERRORS = range(7)

# The moments a card makes a sound, in the order of its page, with the group and name of their rows.
# The numbers are the game's own for what heroes say.
ROWS = {
    "entrance": (SOUNDS, "Entrance"),
    "cast": (SOUNDS, "Cast"),
    "play": (SOUNDS, "Play"),
    "attack": (SOUNDS, "Attack"),
    "death": (SOUNDS, "Death"),
    "trigger": (SOUNDS, "Trigger"),
    "special": (SOUNDS, "Special line"),
    "music": (SOUNDS, "Music"),
    "effect": (SOUNDS, "Effect"),
    "emote 1": (EMOTES, "Greetings"),
    "emote 5": (EMOTES, "Thanks"),
    "emote 2": (EMOTES, "Well played"),
    "emote 33": (EMOTES, "Wow"),
    "emote 3": (EMOTES, "Oops"),
    "emote 6": (EMOTES, "Sorry"),
    "emote 4": (EMOTES, "Threaten"),
    "emote 28": (MATCH, "Chosen"),
    "announcer": (MATCH, "Announcer"),
    "emote 8": (MATCH, "Start of the game"),
    "emote 31": (MATCH, "Start against the same hero"),
    "emote 53": (MATCH, "Greeting the same hero"),
    "emote 10": (MATCH, "Thinking"),
    "emote 11": (MATCH, "Thinking"),
    "emote 12": (MATCH, "Thinking"),
    "emote 9": (MATCH, "Running out of time"),
    "emote 14": (MATCH, "Running low on cards"),
    "emote 15": (MATCH, "Out of cards"),
    "emote 7": (MATCH, "Concede"),
    "emote 34": (HOLIDAYS, "New Year"),
    "emote 30": (HOLIDAYS, "Lunar New Year"),
    "emote 52": (HOLIDAYS, "Noblegarden"),
    "emote 38": (HOLIDAYS, "Midsummer"),
    "emote 48": (HOLIDAYS, "Pirates' Day"),
    "emote 49": (HOLIDAYS, "Hallow's End"),
    "emote 32": (HOLIDAYS, "Winter Veil"),
    "emote 35": (HOLIDAYS, "Fireworks"),
    "emote 36": (HOLIDAYS, "Fireworks"),
    "emote 37": (HOLIDAYS, "Fireworks"),
    "emote 39": (HOLIDAYS, "Fireworks"),
    "emote 40": (HOLIDAYS, "Fireworks"),
    "emote 41": (HOLIDAYS, "Fireworks"),
    "emote 17": (ERRORS, "Not enough mana"),
    "emote 16": (ERRORS, "Need a weapon"),
    "emote 20": (ERRORS, "Minion not ready"),
    "emote 18": (ERRORS, "Minion already attacked"),
    "emote 19": (ERRORS, "Already attacked"),
    "emote 21": (ERRORS, "Hand is full"),
    "emote 22": (ERRORS, "Too many minions"),
    "emote 25": (ERRORS, "Not a valid target"),
    "emote 26": (ERRORS, "Taunt in the way"),
    "emote 23": (ERRORS, "Target is stealthed"),
    "emote 24": (ERRORS, "Can't play that"),
    "emote 27": (ERRORS, "Can't do that"),
}
# What a hero says who isn't allowed to speak (42 to 47), and numbers the game doesn't use.
LEFT_OUT = {f"emote {n}" for n in (0, 42, 43, 44, 45, 46, 47, 75)}

CLASSES = {
    1: "Death Knight",
    2: "Druid",
    3: "Hunter",
    4: "Mage",
    5: "Paladin",
    6: "Priest",
    7: "Rogue",
    8: "Shaman",
    9: "Warlock",
    10: "Warrior",
    14: "Demon Hunter",
}
SILENCED = 188

# What the game plays where nothing should be heard.
SILENCE = "NullSilence"

NO_ENTRANCE = {"voice": 0, "heard": []}

# One row of a card's page while it is being made. Rows are sorted by group and place. `clips` are the
# numbers of the clips that play together.
Row = collections.namedtuple("Row", "group place label clips")


def unique(things):
    """A list without its repeats, also if the things are lists."""
    return [thing for i, thing in enumerate(things) if thing not in things[:i]]


def by_a_hero(moment, lines):
    """If a sound is only there for a hero on the same side, it is the hero who speaks and not the card."""
    return not moment.startswith("emote") and all(
        len(line) > 1 and line[1][0] == "same" and line[1][1] in ("card", "character") for line in lines
    )


def file_names(sounds):
    """{number: a name of its own}. A few clips share a name, so those get their number too."""
    same = collections.Counter(sounds.values())
    return {n: name if same[name] == 1 else f"{name} {n}" for n, name in sounds.items()}


def card_in(name, ids):
    """The card whose id a clip's name starts with, the longest one if there are more. `ids` has them in lower case."""
    words = re.sub(r"^VO_", "", name, flags=re.I).lower().split("_")
    fits = (ids.get("_".join(words[:n])) for n in range(min(4, len(words) - 1), 0, -1))
    return next(filter(None, fits), None)


class Sounds:
    """Turns the game's own links from cards to sounds into the rows of a card's page."""

    def __init__(self, game, cards):
        self._game = game
        self._cards = {card["id"]: card for card in cards}
        self.names = file_names({n: s[0] for n, s in game["sounds"].items() if len(s) > 1 and s[0] != SILENCE})
        self._owners = {i.lower(): i for i in self._cards}
        self.unknown = collections.Counter()  # emotes that nobody has given a name here yet

        linked = {clip for card in game["cards"].values() for _, lines in card for line in lines for clip in line[0]}
        self._entrances = game.get("entrances", {})
        played = [*game.get("casts", {}).values(), *(own["heard"] for own in self._entrances.values())]
        linked |= {clip for heard in played for clip, *_ in heard}
        self._unlinked = collections.defaultdict(list)
        for clip, name in sorted(self.names.items(), key=lambda item: item[1]):
            if clip not in linked:
                self._unlinked[card_in(name, self._owners)].append(clip)

        # What a hero says about a card is written down with the card. This finds it for the hero, by the
        # hero's card id or character number.
        self._said = collections.defaultdict(list)
        for card in cards:
            for moment, lines in game["cards"].get(card["id"], []):
                if by_a_hero(moment, lines):
                    for clips, when in lines:
                        for who in {when[2], self._speaker(clips[0])} - {None}:
                            self._said[who] += [Row(CARDS, card["name"], card["name"], [clip]) for clip in clips]

    def of(self, card):
        """The rows of a card's page: [(group number, label, names of the files that play together)]."""
        rows, together, played = [], collections.defaultdict(list), []
        for i, (moment, lines) in enumerate(self._game["cards"].get(card["id"], [])):
            if by_a_hero(moment, lines):
                for clips, when in lines:
                    speaker = self._speaker(clips[0])
                    who = self._who(when) or (self._cards[speaker]["name"] if speaker else "Hero")
                    rows += [Row(HEROES, who, who, [clip]) for clip in clips]
            elif moment.startswith("music") or self._is_stinger(lines):
                together[f"music {i}"].append(lines)  # not together with the voice, so that both can be heard
                if moment in ("music", "play"):
                    played.append(lines)
            else:
                together[moment].append(lines)
        for moment, sounds in together.items():
            name = moment if moment.startswith("emote") else moment.split()[0]
            if name in ROWS:
                # A spell made from a minion can still have the minion's sounds, but it never plays these.
                if name not in ("attack", "death") or card["type"] in ("MINION", "HERO", "WEAPON"):
                    rows += self._moment(name, sounds)
            elif name not in LEFT_OUT:
                self.unknown[name] += 1
        rows += self._together(card, together.get("play", []), played)
        if card["type"] == "HERO":
            rows += self._said[card["id"]] + self._said[self._game["heroes"].get(card["id"])]
        elif not any(row.group == SOUNDS for row in rows):
            rows += self._by_name(card, voice=False)
        if card["type"] != "HERO":
            rows += self._by_name(card, voice=True)
        return self._finish(rows)

    def _is_stinger(self, lines):
        return all("Stinger" in self.names.get(clip, "") for line in lines for clip in line[0])

    def _together(self, card, voice, music):
        """A row with all that is heard at once when the card is played: the voice and the music of a minion if it has
        both, what it sounds like when it comes into play in its own way, and what a spell sounds like."""
        voice, music = self._usual("play", voice), self._usual("music", music)
        cast = [clip for clip, *_ in self._game.get("casts", {}).get(card["id"], []) if clip in self.names]
        own = [clip for clip, *_ in self._entrances.get(card["id"], NO_ENTRANCE)["heard"] if clip in self.names]
        if not cast and not own and not (voice and music):
            return []
        name = "cast" if cast else "entrance"
        group, label = ROWS[name]
        return [Row(group, list(ROWS).index(name), label, unique(voice + music + own + cast))]

    def _usual(self, moment, sounds):
        """The clips that are heard at a moment if nobody special is there. The game picks one of several versions, and
        some of them are silent. This takes the first one with the most to hear."""
        rows = [row for row in self._moment(moment, sounds) if row.label == ROWS[moment][1]] if sounds else []
        return max(([clip for clip in row.clips if clip in self.names] for row in rows), key=len, default=[])

    def starts(self, card, rows):
        """{file: [seconds, volume, maybe how long]} for what is heard together when the card is played, if not
        everything starts right away and as loud as it can."""
        entrance = self._entrances.get(card["id"], NO_ENTRANCE)
        waits = entrance["voice"]
        starts = self._game.get("starts", {}).get(card["id"], {}).items()
        starts = {clip: [round(seconds + waits, 3), *more] for clip, (seconds, *more) in starts}
        for clip, *start in [*self._game.get("casts", {}).get(card["id"], []), *entrance["heard"]]:
            starts[clip] = start
        own = {self.names[clip]: start for clip, start in starts.items() if clip in self.names}
        labels = {ROWS[name][1] for name in ("entrance", "cast")}
        files = [file for _, label, files in rows if label in labels for file in files]
        return {file: start for file in files if (start := own.get(file, [waits, 1])) != [0, 1]}

    def _by_name(self, card, voice):
        """Rows for sounds that are played by an animation, where nothing looked. Their names tell whose they are."""
        rows = []
        for clip in self._unlinked.get(card["id"], []):
            name = self.names[clip]
            if name.upper().startswith("VO_") != voice:
                continue
            if not voice:
                kind = "music" if re.search(r"_music(_?\d+)?$", name, re.I) else "effect"
            elif re.search(r"_(play|attack|death)(_|\d|$)", name, re.I):
                continue  # another take that the game doesn't use
            else:
                kind = "special"
            rows.append(Row(SOUNDS, list(ROWS).index(kind), ROWS[kind][1], [clip]))
        return rows

    def _moment(self, name, sounds):
        """The rows for one moment. Its sounds play together, and the game picks one clip for each. If a sound has
        a line for a certain opponent or the like, that one plays instead of its usual one."""
        place = list(ROWS).index(name)
        group, label = ROWS[name]

        def choices(*when):
            """For each sound, the clips it has for this condition, or for none."""
            return [unique([clip for clips, *asks in lines if asks == [*when] for clip in clips]) for lines in sounds]

        def pick(options, i):
            return unique([clips[i % len(clips)] for clips in options if clips])

        usual = choices()
        rows = [Row(group, place, label, pick(usual, i)) for i in range(max(map(len, usual)))]
        used = {clip for clips in usual for clip in clips}
        for when in unique([line[1] for lines in sounds for line in lines if len(line) > 1]):
            special = choices(when)
            others = [[] if clips else instead for clips, instead in zip(special, usual)]
            for i in range(max(map(len, special))):
                clips = pick(special, i)
                # Often the same clip is there for each version of a hero. The first one is enough.
                if not used.issuperset(clips):
                    used.update(clips)
                    rows.append(Row(group, place, self._for(label, when, clips[0]), unique(clips + pick(others, 0))))
        return rows

    def _for(self, label, when, clip):
        """The label of a line with a condition, such as "Play against Anduin"."""
        side, _, value = when
        if side == "self":
            return f"{label} when silenced" if value == SILENCED else f"{label} in a special case"
        what = "Start" if label == "Start of the game" else label
        # Without a name for them, the clip's own name still ends with who the line is for.
        who = self._who(when) or self.names.get(clip, "").rstrip("_0123456789").split("_")[-1].title()
        return f"{what} {'against' if side == 'other' else 'with'} {who}"

    def _who(self, when):
        """The name of the card, character or class that a condition asks for, if it has one."""
        _, kind, value = when
        if kind == "class":
            return CLASSES.get(value)
        if kind == "character":
            return self._character(value)
        name = self._cards[value]["name"] if value in self._cards else self._game["names"].get(value, "")
        # "Anduin" is enough for "Anduin Wrynn" and all his other versions. The name has to be there,
        # because a few heroes have someone else's number.
        character = self._character(self._game["heroes"].get(value))
        return character if character and character in name else name.split(",")[0]

    def _character(self, number):
        name = self._game["characters"].get(str(number), "")
        return name if " " in name else re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)  # such as "LichKing"

    def _speaker(self, clip):
        """The card id of the hero who says this, going by the clip's name."""
        return card_in(self.names.get(clip, ""), self._owners)

    def _finish(self, rows):
        """Puts rows in order, drops repeats, numbers the ones that share a label, and gives the files' names."""
        wow = [row.clips for row in rows if row.label == "Wow"]
        found = []
        for row in sorted(rows, key=lambda row: (row.group, row.place)):
            files = [self.names[clip] for clip in row.clips if clip in self.names]
            # At fireworks, most heroes just say "Wow" again.
            if files and not (row.label == "Fireworks" and row.clips in wow):
                found.append((row.group, row.label, files))
        found = unique(found)
        total, used, out = collections.Counter(row[:2] for row in found), collections.Counter(), []
        for group, label, files in found:
            used[group, label] += 1
            number = f" {used[group, label]}" if total[group, label] > 1 else ""
            out.append((group, label + number, files))
        return out


def clean(text):
    """Flavor text without the game's markup."""
    return _one_line(re.sub(r"<[^>]+>|\[x\]", "", text or ""))


def _one_line(text):
    return re.sub(r"\s+", " ", text.replace("\\n", " ").replace("\u00a0", " ")).strip() or None


FIXED = "[x]"


def card_text(card):
    """What it says on a card, with line breaks where the game has them. Of the game's markup, <b> and <i> are left,
    and [x] at the start of a text that mustn't have more lines than these. The game also has spaces that don't break,
    and moves the text with some of them at the ends of lines."""
    text = card.get("text") or ""
    if "{" in text and "{" not in card.get("collectionText", "{"):
        text = card["collectionText"]
    fixed = FIXED in text
    text = text.replace(FIXED, "").replace("\\n", "\n")
    text = re.sub(r"[@\d]?\s*<i>\((?:\{0\} left!|Ready!)\)</i>", "", text)  # only makes sense in a match
    text = text.replace("({0})", "(X)").replace("({1})", "(X)")
    text = re.sub(r"<b>[{}\d, ]+</b>| *\{\d\}", "", text)  # the game fills these in during a match
    text = re.sub(r"[$#](?=\d)", "", text)  # marks for numbers that can grow
    text = re.sub(r"(?<![\s\\])&(?=\s|$)", "", text).replace("\\&", "&")  # another mark for line breaks
    text = text.replace("_", "\u00a0")
    text = re.sub(r"<(/?)([a-zA-Z])>", lambda tag: f"<{tag[1]}{tag[2].lower()}>", text)
    lines = [re.sub(r" (?=[.,])", "", re.sub(r" +", " ", line)).strip(" ") for line in text.split("\n")]
    text = "\n".join(line for line in lines if line.strip())
    return FIXED + text if text and fixed else text or None


# On a card with two classes, the left half has the color of the one that comes first here...
LEFT_TO_RIGHT = [
    "DEATHKNIGHT",
    "DRUID",
    "HUNTER",
    "MAGE",
    "PALADIN",
    "PRIEST",
    "ROGUE",
    "SHAMAN",
    "WARLOCK",
    "WARRIOR",
    "DEMONHUNTER",
]
# ...except for these. All of this is from Blizzard's own pictures of cards.
RIGHT_TO_LEFT = {
    ("DEATHKNIGHT", "HUNTER"),
    ("DRUID", "HUNTER"),
    ("DRUID", "PRIEST"),
    ("HUNTER", "DEMONHUNTER"),
    ("HUNTER", "MAGE"),
    ("MAGE", "SHAMAN"),
    ("MAGE", "WARLOCK"),
    ("MAGE", "WARRIOR"),
    ("PALADIN", "WARRIOR"),
    ("PRIEST", "ROGUE"),
    ("ROGUE", "DEMONHUNTER"),
}


def classes(card):
    """A card's classes, those of a card with two from left to right."""
    names = card.get("classes") or [card.get("cardClass") or "NEUTRAL"]
    if len(names) != 2 or not set(names) <= set(LEFT_TO_RIGHT):
        return names
    pair = sorted(names, key=LEFT_TO_RIGHT.index)
    return pair[::-1] if tuple(pair) in RIGHT_TO_LEFT else pair


def runes(needed):
    """What a Death Knight's card needs, such as "2 Blood, 1 Frost"."""
    return ", ".join(f"{needed[rune]} {rune}" for rune in sorted(needed))


def as_lines(rows):
    """Text with a line for each row and tabs in it. The app opens much faster with this than with JSON, because
    it can leave the text alone until someone opens a card."""
    return "\n".join("\t".join(map(str, row)) for row in rows)


def stored_file(entry):
    return dict(zip(("key", "start"), entry))


def _art_file(art, cards):
    textures, files = {}, {}

    def renumber(part):
        """The numbers of the textures in the whole list turn into numbers in this file's own list."""
        out = dict(part)
        for name in ("main", "mask", "texture", "flow"):
            if isinstance(part.get(name), int):
                out[name] = textures.setdefault(part[name], len(textures))
        for name in ("layers", "effects"):
            if name in part:
                out[name] = [renumber(one) for one in part[name]]
        return out

    looks = {card: {version: renumber(look) for version, look in looks.items()} for card, looks in cards.items()}
    rows = [art["textures"][n] for n in textures]
    return {
        "version": art["version"],
        "servers": art["servers"],
        "textures": [[files.setdefault(file, len(files)), *about] for file, *about in rows],
        "files": [stored_file(art["files"][n]) for n in files],
        "cards": looks,
    }


def add_art(index, art):
    """Files that say how to draw each set's golden and signature art, as {set: text}. The index gets a mark for each
    of them, so the app knows if the file it has is the right one. `art` is from game_art.py."""
    looks = collections.defaultdict(dict)
    for card in index["cards"]:
        if card["id"] in art["cards"]:
            looks[card["set"]][card["id"]] = art["cards"][card["id"]]
    files = {code: json.dumps(_art_file(art, cards), separators=(",", ":")) for code, cards in looks.items()}
    for entry in index["sets"]:
        if entry["id"] in files:
            entry["art"] = hashlib.sha1(files[entry["id"]].encode()).hexdigest()[:12]
    return files


def add_frames(index, frames):
    """The file that says how to draw whole cards. The index gets a mark for it, like for the files with art. `frames`
    is from game_frames.py."""
    ids = {card["id"] for card in index["cards"]}
    text = json.dumps(
        frames
        | {
            "files": [stored_file(file) for file in frames["files"]],
            "cards": {card: look for card, look in frames["cards"].items() if card in ids and look},
        },
        separators=(",", ":"),
    )
    index["frames"] = hashlib.sha1(text.encode()).hexdigest()[:12]
    return text


def add_models(index, models):
    """The file that says how to draw the models on diamond cards, for which the index gets a mark too. Those cards get
    another version. `models` is from diamond_models.py."""
    cards = {}
    for card in index["cards"]:
        if card["id"] in models["cards"]:
            cards[card["id"]] = models["cards"][card["id"]]
            card["versions"] = [*card.get("versions", ()), DIAMOND]
    text = json.dumps(
        models | {"files": [stored_file(file) for file in models["files"]], "cards": cards}, separators=(",", ":")
    )
    index["models"] = hashlib.sha1(text.encode()).hexdigest()[:12]
    return text


def game_files(game, names, used):
    """Where the game keeps the sounds in `used`, with a line for each: its name, the file's number, and its
    place in that file (see sound_places.py)."""
    numbers = {name: number for number, name in names.items()}
    files, headers, rows = {}, {}, []
    for name in sorted(used):
        _, checksum, file, *place = game["sounds"][numbers[name]]
        rows.append((name, " ".join(map(str, [files.setdefault(file, len(files)), *place]))))
        if checksum:
            headers[str(checksum)] = game["headers"][str(checksum)]
    return {
        "version": game["version"],
        "servers": game["servers"],
        "files": [stored_file(game["files"][i]) for i in files],
        "headers": headers,
        "sounds": as_lines(rows),
    }


def build(cards, table, now, game, art, scenes=None):
    """The whole index, the codes of new sets, and the emotes without a name. `game` is from game_sounds.py, `art` from
    game_art.py, and `scenes` is {card: name of the file with its entrance}."""
    cards = [{"type": "MINION"} | c for c in cards]
    ids = {c["id"] for c in cards}
    sounds = Sounds(game, cards)
    out, counts, unknown, used = [], {}, [], set()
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
            "classes": classes(c),
            "type": c["type"],
            "rarity": c.get("rarity", "FREE"),
        }
        # Players build Zilliax Deluxe 3000 themselves, and until then the game shows no numbers on it.
        unfinished = c["type"] == "MINION" and c.get("health") == 0
        if "cost" in c and c.get("set") != "HERO_SKINS" and not unfinished:
            entry["cost"] = c["cost"]
        if c["type"] in ("MINION", "WEAPON", "LOCATION") and not unfinished:
            # Weapons and locations have durability where a minion has health. HearthstoneJSON has it in either
            # field, and then a 0 in the other.
            for key, value in (("attack", c.get("attack")), ("health", c.get("durability") or c.get("health"))):
                if value is not None:
                    entry[key] = value
        school = [c["spellSchool"]] if "spellSchool" in c else []
        for key, value in (
            ("armor", c.get("armor")),
            ("text", card_text(c)),
            ("kinds", c.get("races", school)),
            ("runes", runes(game["runes"].get(c["id"], {}))),
            ("flavor", clean(c.get("flavor"))),
            ("artist", c.get("artist")),
            ("versions", list(art["cards"].get(c["id"], ()))),
            ("scene", c["type"] == "MINION" and (scenes or {}).get(c["id"])),
        ):
            if value:
                entry[key] = value
        if c["id"].startswith("CORE_") and c["id"][5:] in ids:
            entry["copy"] = True
        rows = sounds.of(c)
        if rows:
            entry["sounds"] = as_lines((group, label, *files) for group, label, files in rows)
            used.update(name for _, _, files in rows for name in files)
        starts = sounds.starts(c, rows)
        if starts:
            entry["starts"] = as_lines((name, *start) for name, start in starts.items())
        out.append(entry)
        counts[entry["set"]] = counts.get(entry["set"], 0) + 1
    landings = [sounds.names.get(clip, "") for clip in game.get("landings", ())]
    used.update(filter(None, landings))
    # Newest first: the game numbers its cards as they are added. The app shows them in this order when asked.
    added = {c["id"]: c.get("dbfId", 0) for c in cards}
    out.sort(key=lambda entry: added[entry["id"]], reverse=True)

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
                    "year": int(now[:4]),
                    "group": "standard",
                    "count": n,
                }
            )
    order = {"standard": 0, "wild": 1, "heroes": 2}
    rank = {code: i for i, code in enumerate(table)}
    sets.sort(key=lambda s: (order[s["group"]], rank.get(s["id"], -1)))
    index = {
        "schema": SCHEMA,
        "built": now,
        "art": ART,
        "groups": GROUPS,
        "sets": sets,
        "cards": out,
        "landings": landings,
        "game": game_files(game, sounds.names, used),
    }
    return index, sorted(set(unknown)), sounds.unknown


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
    for kind in ("MINION", "WEAPON", "LOCATION"):
        cards = [c for c in index["cards"] if c["type"] == kind]
        if sum(bool(c.get("health")) and ("attack" in c or kind == "LOCATION") for c in cards) < len(cards) * 0.9:
            problems.append(f"{kind.lower()}s without their numbers")
    for what, has, least in (
        ("sounds", lambda c: c.get("sounds"), 0.7),
        ("text", lambda c: c.get("text"), 0.8),
        ("golden art", lambda c: "golden" in c.get("versions", ()), 0.9),
    ):
        n = sum(1 for c in index["cards"] if has(c))
        if n < len(index["cards"]) * least:
            problems.append(f"only {n} cards with {what}")
    return problems


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=180) as response:
        raw = response.read()
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


TYPES = ["HERO", "LOCATION", "MINION", "SPELL", "WEAPON"]


def check_frames(index, frames):
    """The same for how to draw whole cards. A type that the game has only just got isn't a problem: until someone adds
    its frame, the app shows ready-made pictures of those cards."""
    cards = index["cards"]
    problems = [
        f"no {version} frame for a {kind.lower()}"
        for kind in TYPES
        for version in ("normal", "golden", *([DIAMOND] if kind == "MINION" else []))
        if version not in frames["frames"].get(kind, {})
    ]
    marked = sum(1 for c in cards if "mark" in frames["cards"].get(c["id"], {}))
    if marked < len(cards) * 0.7:
        problems.append(f"only {marked} cards with the icon of their set")
    return problems


def check_models(index):
    """The same for the models on diamond cards."""
    diamonds = sum(DIAMOND in c.get("versions", ()) for c in index["cards"])
    return [] if diamonds >= 100 else [f"only {diamonds} diamond cards"]


def check_scenes(index):
    """The same for minions that come into play in their own way."""
    scenes = sum("scene" in c for c in index["cards"])
    return [] if scenes >= 500 else [f"only {scenes} cards with an entrance of their own"]


def copy_scenes(index, source, folder):
    """Gives the app the files for the entrances that its cards have. The result is how large each of them is."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    names = sorted({c["scene"] for c in index["cards"] if "scene" in c})
    for name in names:
        shutil.copyfile(source / f"{name}.json", folder / f"{name}.json")
    return [(folder / f"{name}.json").stat().st_size for name in names]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=pathlib.Path)
    parser.add_argument("--game-sounds", required=True, type=pathlib.Path, help="made by game_sounds.py")
    parser.add_argument("--game-art", required=True, type=pathlib.Path, help="made by game_art.py")
    parser.add_argument("--game-frames", required=True, type=pathlib.Path, help="made by game_frames.py")
    parser.add_argument("--game-models", required=True, type=pathlib.Path, help="made by diamond_models.py")
    parser.add_argument("--game-entrances", required=True, type=pathlib.Path, help="a folder made by entrances.py")
    args = parser.parse_args()

    cards = fetch(CARDS_URL)
    table = json.loads(SETS_FILE.read_text())
    game = json.loads(args.game_sounds.read_text())
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    art = json.loads(args.game_art.read_text())
    scenes = json.loads((args.game_entrances / "entrances.json").read_text())["cards"]
    index, unknown, emotes = build(cards, table, now, game, art, scenes)
    files = add_art(index, art)
    frames = json.loads(args.game_frames.read_text())
    files[FRAMES] = add_frames(index, frames)
    files[MODELS] = add_models(index, json.loads(args.game_models.read_text()))

    problems = check(index) + check_frames(index, frames) + check_models(index) + check_scenes(index)
    if problems:
        sys.exit("Index not written: " + "; ".join(problems))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    folder = args.out.with_name("art")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    for code, text in files.items():
        (folder / f"{code}.json").write_text(text)
    scenes = copy_scenes(index, args.game_entrances, args.out.with_name("entrances"))

    with_sounds = sum(1 for c in index["cards"] if c.get("sounds"))
    rows = sum(len(c["sounds"].splitlines()) for c in index["cards"] if "sounds" in c)
    print(f"{len(index['cards'])} cards in {len(index['sets'])} sets, {with_sounds} with sounds, {rows} rows")
    for stat in ("cost", "attack", "health"):
        types = collections.Counter(c["type"] for c in index["cards"] if stat in c)
        print(f"  with {stat}: " + ", ".join(f"{n} {name.lower()}s" for name, n in types.most_common()))
    print(f"{args.out.stat().st_size / 1e6:.1f} MB")
    versions = collections.Counter(version for c in index["cards"] for version in c.get("versions", ()))
    sizes = [file.stat().st_size for file in folder.iterdir()]
    print(f"{dict(versions)}, {len(sizes)} files with {sum(sizes) / 1e6:.1f} MB on how to draw them")
    print(f"{sum('scene' in c for c in index['cards'])} cards with {len(scenes)} entrances, {sum(scenes) / 1e6:.1f} MB")
    traits = collections.Counter(name for look in frames["cards"].values() for name in look.get("traits", ()))
    pairs = sum(len(c["classes"]) == 2 for c in index["cards"])
    print(
        f"{sum('mark' in look for look in frames['cards'].values())} cards with their set's icon, {pairs} with two classes, {dict(traits)}"
    )
    kinds = collections.Counter(kind for c in index["cards"] for kind in c.get("kinds", ()))
    print("Kinds: " + ", ".join(f"{kind} {n}" for kind, n in kinds.most_common()))
    odd = [c["id"] for c in index["cards"] if re.search(r"[{}@|$#_\[\]]", c.get("text", "").removeprefix(FIXED))]
    if odd:
        print(f"Texts with something left in them: {len(odd)}, such as {', '.join(odd[:9])}")
    print(f"{len(index['game']['sounds'].splitlines())} sound files from Hearthstone {game['version']}")
    for s in index["sets"][:8]:
        voiced = sum(1 for c in index["cards"] if c["set"] == s["id"] and c.get("sounds"))
        print(f"  {s['name']}: {s['count']} cards, {voiced} with sounds")
    for emote, heroes in emotes.items():
        print(f"Left out because it has no name in build_index.py yet: {emote}, which {heroes} heroes have")
    if unknown:
        print("Not in tools/sets.json yet: " + ", ".join(unknown))
    new = sorted({c["type"] for c in index["cards"]} - set(TYPES))
    if new:
        print("Without a frame in tools/game_frames.py yet: " + ", ".join(new))


if __name__ == "__main__":
    main()
