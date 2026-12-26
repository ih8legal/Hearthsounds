"""Finds out from the game's own files which sounds belong to which card.

The game refers to its parts by number, like "Play.prefab:1bc0e4bda756b6546a1473fecb24ac58". Three of
its files are maps to the rest, and from there it goes step by step:

1. The manifest says which number is which card's definition, and which file every number is in.
   The tables say which cards are collectible, and which character a hero is.
2. A card's definition names a small "sound prefab" for each moment the card makes a sound.
3. A sound prefab names the audio clips. Some lines come with a condition, such as the hero they are
   aimed at.

The result for each card is a list of [moment, lines], one for each sound prefab. What belongs to the
same moment plays together, and of a prefab's lines the game uses only one.

- moment: play, attack, death or music, or one of these with a number: trigger, announcer, and emote,
  where it is the game's own number for what a hero says. Music that isn't for when the card is played has
  its moment too, such as "music trigger 1".
- lines: [clips] or [clips, condition]. The one without a condition is used if no condition is met.
- clips: the numbers of audio clips. If there are more than one, the game picks one at random.
- condition: [side, kind, value]. It asks for a certain card, character (number), class (number) or tag
  on the "same" side as the card, on the "other" side, or on "any" side. "self" asks for a tag on the
  card itself.
"""

import collections
import re

NUMBER = re.compile(r":([0-9a-f]{32})$")
COLLECTIBLE, CHARACTER, TYPE = 321, 2839, 202
SPELL = 5
RUNES = {2196: "Blood", 2197: "Frost", 2198: "Unholy"}
SIDES = {1: "same", 2: "other", 3: "same", 4: "other"}

MOMENTS = {
    "m_PlayEffectDef": "play",
    "m_AttackEffectDef": "attack",
    "m_DeathEffectDef": "death",
    "m_TriggerEffectDefs": "trigger",
    "m_AdditionalPlayEffectDefs": "trigger",
    "m_SubOptionEffectDefs": "trigger",
    "m_SubSpellEffectDefs": "trigger",
    "m_LifetimeEffectDef": "trigger",
    "m_AnnouncerLinePath": "announcer",
    "m_AnnouncerLineBeforeVersusPath": "announcer",
    "m_AnnouncerLineAfterVersusPath": "announcer",
}


def number(reference):
    found = NUMBER.search(reference or "")
    return found and found.group(1)


def read_manifest(file):
    """({card: number of its definition}, {number: name of the file it is in})."""
    maps = {tree["m_Name"]: tree for tree in file.scripts()}
    cards, catalog = maps["cards_map"]["map"], maps["base_assets_catalog"]
    names = catalog["m_bundleNames"]
    return (
        {card: number(ref) for card, ref in zip(cards["keys"], cards["values"])},
        {asset["guid"]: names[asset["bundleId"]] for asset in catalog["m_assets"]},
    )


Tables = collections.namedtuple("Tables", "collectible heroes characters names runes spells")


def read_tables(file):
    """Which cards are collectible, {hero: number of its character}, the names of characters and cards,
    {card: {rune: how many of it the card needs}}, and which cards are spells."""
    tables = {}
    for tree in file.scripts({"CARD", "CARD_TAG", "CHARACTER"}):
        tables[tree["m_Name"]] = next(rows for rows in tree.values() if isinstance(rows, list))
    ids = {card["m_ID"]: card["m_noteMiniGuid"] for card in tables["CARD"]}
    tags = [t for t in tables["CARD_TAG"] if not t["m_isReferenceTag"] and t["m_cardId"] in ids and t["m_tagValue"]]
    runes = collections.defaultdict(dict)
    for t in tags:
        if t["m_tagId"] in RUNES:
            runes[ids[t["m_cardId"]]][RUNES[t["m_tagId"]]] = t["m_tagValue"]
    return Tables(
        {ids[t["m_cardId"]] for t in tags if t["m_tagId"] == COLLECTIBLE},
        {ids[t["m_cardId"]]: t["m_tagValue"] for t in tags if t["m_tagId"] == CHARACTER},
        {str(who["m_characterTagId"]): who["m_name"].strip() for who in tables["CHARACTER"]},
        {card["m_noteMiniGuid"]: card["m_name"]["m_locValues"][0].strip() for card in tables["CARD"]},
        dict(runes),
        {ids[t["m_cardId"]] for t in tags if t["m_tagId"] == TYPE and t["m_tagValue"] == SPELL},
    )


# What changes how a whole card looks, by the game's number for it. "elite" is the dragon around legendary cards.
TRAITS = {
    114: "elite",
    1720: "tradeable",
    2785: "forge",
    4354: "prepare",
    482: "GRIMY_GOONS",
    483: "JADE_LOTUS",
    484: "KABAL",
    3457: "ZERG",
    3458: "TERRAN",
    3469: "PROTOSS",
}
HIDE_MARK, MARK_OF_SET = 1107, 1517


def read_looks(file):
    """{collectible card: {"mark": reference to its set's icon, "traits": [...]}}."""
    names = {"CARD", "CARD_TAG", "CARD_SET", "CARD_SET_TIMING"}
    tables = {t["m_Name"]: next(rows for rows in t.values() if isinstance(rows, list)) for t in file.scripts(names)}
    tags = collections.defaultdict(dict)
    for t in tables["CARD_TAG"]:
        if not t["m_isReferenceTag"] and t["m_tagValue"]:
            tags[t["m_cardId"]][t["m_tagId"]] = t["m_tagValue"]
    sets = {t["m_cardId"]: t["m_cardSetId"] for t in tables["CARD_SET_TIMING"]}
    icons = {s["m_ID"]: s["m_cardWatermarkTexture"] for s in tables["CARD_SET"]}
    looks = {}
    for card in tables["CARD"]:
        own = tags[card["m_ID"]]
        if COLLECTIBLE in own:
            icon = card["m_watermarkTextureOverride"] or icons.get(own.get(MARK_OF_SET, sets.get(card["m_ID"])))
            look = looks[card["m_noteMiniGuid"]] = {"traits": [name for tag, name in TRAITS.items() if tag in own]}
            if icon and HIDE_MARK not in own:
                look["mark"] = icon
    return looks


def match_case(lines, ids):
    """Writes the card ids in the lines' conditions like everywhere else. The game isn't strict about upper case."""
    ids = {i.lower(): i for i in ids}
    for _, *when in lines:
        if when and when[0][1] == "card":
            when[0][2] = ids.get(when[0][2].lower(), when[0][2])


def _all(value):
    return value if isinstance(value, list) else [value]


def read_definition(file, card):
    """[(moment, number of a sound prefab)] from a card's definition."""
    out, used = [], collections.Counter()
    for tree in file.parts(card):
        if "m_PlayEffectDef" not in tree:
            continue
        for field, moment in MOMENTS.items():
            for effect in _all(tree.get(field) or []):
                sounds = [effect] if isinstance(effect, str) else effect["m_SoundSpellPaths"]
                used[moment] += 1
                once = moment in ("play", "attack", "death")
                out += [(moment if once else f"{moment} {used[moment]}", number(sound)) for sound in sounds]
        for emote in tree.get("m_EmoteDefs") or []:
            out.append((f"emote {emote['m_emoteType']}", number(emote["m_emoteSoundSpellPath"])))
    return [(moment, sound) for moment, sound in out if sound]


def read_effect(file, card):
    """The number of the effect that a card's definition names for when it is played, or None."""
    scripts = [tree for tree in file.parts(card) if "m_PlayEffectDef" in tree]
    return number(scripts[0]["m_PlayEffectDef"].get("m_SpellPath")) if scripts else None


def read_sound(file, prefab):
    """(is it music, lines) from a sound prefab."""
    parts = file.parts(prefab)
    music = any("m_MusicStingerData" in tree for tree in parts)
    scripts = [tree for tree in parts if "m_CardSoundData" in tree]
    if scripts:
        return music, [line for tree in scripts for line in _lines(file, tree, {})]
    # The announcer's lines and a few effects have no script that says what to play.
    return music, [[clips] for clips in _clips_below(file, prefab)]


def read_starts(file, prefab):
    """{clip: [seconds, volume]} for what a sound prefab usually plays, if it waits first or is turned down."""
    out = {}
    for tree in file.parts(prefab):
        data = tree.get("m_CardSoundData") or {}
        source = data.get("m_AudioSource") or {}
        if source.get("m_PathID") and not source["m_FileID"]:
            start = [round(data.get("m_DelaySec", 0), 3), round(file.tree(source["m_PathID"])["m_Volume"], 3)]
            if start != [0, 1]:
                clips = _clips(file.parts(file.owner(source["m_PathID"])))
                out |= {clip: start for choices in clips for clip in choices}
    return out


def _lines(file, node, around):
    """Goes through a script's fields. A line's condition can be next to it or around it."""
    if isinstance(node, list):
        return [line for item in node for line in _lines(file, item, around)]
    if not isinstance(node, dict):
        return []
    around = around | {key: value for key, value in node.items() if not isinstance(value, (dict, list))}
    lines = []
    source = node.get("m_AudioSource")
    if source and source["m_PathID"] and not source["m_FileID"]:
        condition = _condition(around, node.get("m_TagRequirements"))
        for clips in _clips(file.parts(file.owner(source["m_PathID"]))):
            lines.append([clips, condition] if condition else [clips])
    for value in node.values():
        lines += _lines(file, value, around)
    return lines


def _condition(fields, own_tags):
    if own_tags:
        return ["self", "tag", own_tags[0]["m_Tag"]]
    side = SIDES.get(fields.get("m_SideToSearch"), "any")
    if fields.get("m_CardId"):
        return [side, "card", fields["m_CardId"]]
    if fields.get("m_RequireTag") == CHARACTER:
        return [side, "character", fields["m_TagValue"]]
    if fields.get("m_Class"):
        return [side, "class", fields["m_Class"]]
    if fields.get("m_RequireTag"):
        return [side, "tag", fields["m_RequireTag"]]
    return None


def _clips(parts):
    """[clips] for each sound among the parts of a thing."""
    out = []
    for tree in parts:
        if "m_AudioClip" in tree and "m_RandomClips" in tree:
            random = [number(choice["m_Clip"]) for choice in tree["m_RandomClips"]]
            clips = [clip for clip in random or [number(tree["m_AudioClip"])] if clip]
            if clips:
                out.append(list(dict.fromkeys(clips)))
    return out


def _clips_below(file, thing):
    out, todo = [], [thing]
    while todo:
        thing = todo.pop(0)
        out += _clips(file.parts(thing))
        todo += file.children(thing)
    return out
