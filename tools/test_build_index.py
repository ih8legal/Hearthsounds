import hashlib
import json
import pathlib
import unittest

import build_index as b

TABLE = {
    "BE": {"name": "Reign of the Black Empire", "year": 2026, "group": "standard"},
    "LEGACY": {"name": "Legacy", "year": 2014, "group": "wild"},
    "HERO_SKINS": {"name": "Heroes", "year": 2014, "group": "heroes"},
    "CORE": {"name": "Core", "year": 2026, "group": "standard"},
    "EXPERT1": {"into": "LEGACY"},
    "VANILLA": {"skip": True},
}


def game(cards, *more, **rest):
    """What game_sounds.py makes, without what older lists don't have: "casts" and "starts". `cards` has clips by name here,
    and nothing links to the clips in `more`."""
    names = {clip for card in cards.values() for _, lines in card for line in lines for clip in line[0]} | set(more)
    numbers = {name: f"{i:032x}" for i, name in enumerate(sorted(names), 1)}
    links = {
        card: [[moment, [[[numbers[c] for c in clips], *when] for clips, *when in lines]] for moment, lines in moments]
        for card, moments in cards.items()
    }
    empty = {"heroes": {}, "characters": {}, "names": {}, "runes": {}, "headers": {}, "version": "1", "servers": []}
    sounds = {number: [name, 0, 0, 1, 1] for name, number in numbers.items()}
    return empty | {"cards": links, "sounds": sounds, "files": [["aa11", 0]]} | rest


SILENT = game({})
PLAIN = {"cards": {}}  # what game_art.py makes when no card has another version


def one(moment, *clips):
    """A moment with a single line. The game picks one of the clips."""
    return [moment, [[list(clips)]]]


class CardSounds(unittest.TestCase):
    """From the game's links to the rows on a card's page."""

    def rows(self, found, card="A", card_type="MINION", others=()):
        cards = [{"id": card, "name": "A Card", "type": card_type}, *others]
        self.sounds = b.Sounds(found, cards)
        return self.rows_of(cards[0])

    def rows_of(self, card):
        return [(b.GROUPS[group], label, list(files)) for group, label, files in self.sounds.of(card)]

    def labels(self, *args, **more):
        return [label for _, label, _ in self.rows(*args, **more)]

    def test_a_minion_gets_play_attack_death_then_music(self):
        leeroy = [
            one("death", "VO_EX1_116_Death_03"),
            one("music", "Leeroy_Jenkins_Music"),
            one("play", "VO_EX1_116_Play_01"),
            one("attack", "VO_EX1_116_Attack_02"),
        ]
        self.assertEqual(
            self.rows(game({"A": leeroy})),
            [
                ("Sounds", "Entrance", ["VO_EX1_116_Play_01", "Leeroy_Jenkins_Music"]),
                ("Sounds", "Play", ["VO_EX1_116_Play_01"]),
                ("Sounds", "Attack", ["VO_EX1_116_Attack_02"]),
                ("Sounds", "Death", ["VO_EX1_116_Death_03"]),
                ("Sounds", "Music", ["Leeroy_Jenkins_Music"]),
            ],
        )

    def test_music_is_found_by_its_name_too(self):
        found = game({"A": [one("play", "VO_Play"), one("play", "Cursed_Play_Stinger_3")]})
        self.assertEqual(self.labels(found), ["Entrance", "Play", "Music"])
        self.assertEqual(self.labels(game({"A": [one("play", "WildBloodstinger_Play")]})), ["Play"])

    def test_an_entrance_is_what_plays_together_when_the_card_is_played(self):
        voice = ["play", [[["VO_1", "VO_2"]], [["VO_Uther"], ["other", "class", 5]]]]
        both = [
            voice,
            one("play", "roar"),
            one("music trigger 1", "Later"),
            one("music", "Horns"),
            one("music", "Drums"),
        ]
        found = game({"A": both})
        self.assertEqual(self.rows(found)[0], ("Sounds", "Entrance", ["VO_1", "roar", "Horns", "Drums"]))
        self.assertEqual(self.labels(found).count("Entrance"), 1)
        for alone in (
            [voice],
            [one("music", "Horns")],
            [voice, one("music trigger 1", "Later")],
            [["play", [[["VO_Uther"], ["other", "class", 5]]]], one("music", "Horns")],
        ):
            self.assertNotIn("Entrance", self.labels(game({"A": alone})))

    def test_an_entrance_has_a_voice_and_music_that_can_be_heard(self):
        music = one("music", "Horns")
        found = game({"A": [one("play", "NullSilence", "VO_Play"), music]})
        self.assertEqual(self.rows(found)[0], ("Sounds", "Entrance", ["VO_Play", "Horns"]))
        found = game({"A": [one("play", "Lost"), music]})
        for sound in found["sounds"].values():
            if sound[0] == "Lost":
                del sound[1:]
        self.assertEqual(self.labels(found), ["Music"])
        self.assertEqual(self.labels(game({"A": [one("play", "NullSilence"), music]})), ["Music"])

    def test_when_the_parts_of_an_entrance_start(self):
        found = game(
            {"A": [one("play", "VO_Play"), one("play", "roar"), one("music", "Horns")], "B": [one("play", "VO_B")]}
        )
        clip = {sound[0]: number for number, sound in found["sounds"].items()}
        found["starts"] = {"A": {clip["VO_Play"]: [0.25, 1], clip["Horns"]: [0, 0.8]}, "B": {clip["VO_B"]: [2, 1]}}
        cards = [{"id": card, "name": card, "type": "MINION"} for card in "AB"]
        sounds = b.Sounds(found, cards)
        self.assertEqual(
            [sounds.starts(card, sounds.of(card)) for card in cards], [{"VO_Play": [0.25, 1], "Horns": [0, 0.8]}, {}]
        )

    def test_a_minion_that_comes_into_play_in_its_own_way(self):
        found = game({"A": [one("play", "VO_Play"), one("music", "Horns")], "B": []}, "crash", "roar")
        clip = {sound[0]: number for number, sound in found["sounds"].items()}
        found["starts"] = {"A": {clip["VO_Play"]: [0.25, 0.9]}}
        found["entrances"] = {
            "A": {"voice": 1.5, "heard": [[clip["crash"], 0, 1], [clip["roar"], 0.7, 0.5, 2]]},
            "B": {"voice": 0, "heard": [[clip["crash"], 0, 1]]},
        }
        cards = [{"id": card, "name": card, "type": "MINION"} for card in "AB"]
        sounds = b.Sounds(found, cards)
        rows = [sounds.of(card) for card in cards]
        self.assertEqual(rows[0][0][1:], ("Entrance", ["VO_Play", "Horns", "crash", "roar"]))
        self.assertEqual(rows[1][0][1:], ("Entrance", ["crash"]))
        starts = [sounds.starts(card, own) for card, own in zip(cards, rows)]
        self.assertEqual(starts, [{"VO_Play": [1.75, 0.9], "Horns": [1.5, 1], "roar": [0.7, 0.5, 2]}, {}])

    def test_a_spell_has_what_is_heard_when_it_is_cast(self):
        found = game({"A": [one("music", "Horns")]}, "whoosh", "bang", "Lost", "A_Effect")
        clip = {sound[0]: number for number, sound in found["sounds"].items()}
        del found["sounds"][clip["Lost"]][1:]
        found["casts"] = {
            "A": [
                [clip["whoosh"], 0, 1],
                [clip["Lost"], 0.5, 1],
                [clip["bang"], 1.4, 0.7],
                [clip["A_Effect"], 2, 1, 0.5],
            ]
        }
        card = {"id": "A", "name": "A", "type": "SPELL"}
        sounds = b.Sounds(found, [card])
        rows = sounds.of(card)
        self.assertEqual([label for _, label, _ in rows], ["Cast", "Music"])
        self.assertEqual(rows[0][2], ["Horns", "whoosh", "bang", "A_Effect"])
        self.assertEqual(sounds.starts(card, rows), {"bang": [1.4, 0.7], "A_Effect": [2, 1, 0.5]})

    def test_what_belongs_to_the_same_moment_plays_together(self):
        found = game({"A": [one("attack", "VO_Attack"), one("attack", "1H_Staff_Underlay_Attack")]})
        self.assertEqual(self.rows(found), [("Sounds", "Attack", ["VO_Attack", "1H_Staff_Underlay_Attack"])])

    def test_random_lines_each_get_a_numbered_row(self):
        found = game({"A": [one("play", "VO_1", "VO_2"), one("play", "laugh")]})
        self.assertEqual(
            self.rows(found), [("Sounds", "Play 1", ["VO_1", "laugh"]), ("Sounds", "Play 2", ["VO_2", "laugh"])]
        )

    def test_every_random_clip_is_in_a_row_even_if_two_sounds_have_them(self):
        heckler = [one("play", "taunt1", "taunt2"), one("play", "laugh1", "laugh2", "laugh3")]
        self.assertEqual(
            [files for _, _, files in self.rows(game({"A": heckler}))],
            [["taunt1", "laugh1"], ["taunt2", "laugh2"], ["taunt1", "laugh3"]],
        )

    def test_a_line_for_someone_plays_with_the_moments_other_sounds(self):
        voice = [[["VO_Play"]], [["VO_Uther_1", "VO_Uther_2"], ["other", "character", 13]]]
        found = game({"A": [one("play", "sword1", "sword2"), ["play", voice]]}, characters={"13": "Uther"})
        self.assertEqual(
            [row[1:] for row in self.rows(found)],
            [
                ("Play 1", ["sword1", "VO_Play"]),
                ("Play 2", ["sword2", "VO_Play"]),
                ("Play against Uther 1", ["VO_Uther_1", "sword1"]),
                ("Play against Uther 2", ["VO_Uther_2", "sword1"]),
            ],
        )

    def test_when_silenced_each_sound_plays_what_it_has_for_that(self):
        silenced = ["self", "tag", b.SILENCED]
        lucentbark = [["death", [[["VO_Resurrected"]], [["VO_Death"], silenced]]], ["death", [[["bark"], silenced]]]]
        self.assertEqual(
            [row[1:] for row in self.rows(game({"A": lucentbark}))],
            [("Death", ["VO_Resurrected"]), ("Death when silenced", ["VO_Death", "bark"])],
        )

    def test_a_spell_leaves_out_what_a_minion_would_do(self):
        moments = [one("play", "Robot_Play"), one("attack", "Robot_Attack"), one("death", "Robot_Death")]
        self.assertEqual(self.labels(game({"A": moments}), card_type="SPELL"), ["Play"])
        self.assertEqual(self.labels(game({"A": moments}), card_type="LOCATION"), ["Play"])
        self.assertEqual(self.labels(game({"A": moments}), card_type="WEAPON"), ["Play", "Attack", "Death"])

    def test_lines_for_someone_say_who(self):
        play = [
            [["VO_Play"]],
            [["VO_Anduin"], ["other", "card", "HERO_09"]],
            [["VO_Illidan"], ["other", "character", 13]],
            [["VO_Druid"], ["other", "class", 2]],
            [["VO_Friend"], ["same", "card", "BOSS_1"]],
            [["VO_King"], ["other", "character", 38]],
            [["VO_A_Male_Human_Play_THRALL_01"], ["other", "card", "GONE"]],
            [["VO_Tag"], ["self", "tag", 5]],
        ]
        trigger = [[["VO_Trigger"]], [["VO_Quiet"], ["self", "tag", b.SILENCED]]]
        found = game(
            {"A": [["play", play], ["trigger 1", trigger]]},
            heroes={"HERO_09": 9},
            characters={"9": "Anduin", "13": "Illidan", "38": "LichKing"},
            names={"HERO_09": "Anduin Wrynn", "BOSS_1": "Diablo, Lord of Terror"},
        )
        self.assertEqual(
            self.labels(found),
            [
                "Play",
                "Play against Anduin",
                "Play against Illidan",
                "Play against Druid",
                "Play with Diablo",
                "Play against Lich King",
                "Play against Thrall",
                "Play in a special case",
                "Trigger",
                "Trigger when silenced",
            ],
        )

    def test_the_same_clip_for_each_version_of_a_hero_is_one_row(self):
        lines = [[["VO_Play"]], *([["VO_Jaina"], ["other", "card", hero]] for hero in ("HERO_08", "HERO_08a"))]
        found = game({"A": [["play", lines]]}, names={"HERO_08": "Jaina", "HERO_08a": "Khadgar"})
        self.assertEqual(self.labels(found), ["Play", "Play against Jaina"])

    def test_what_a_hero_says_about_a_card_is_on_both_pages(self):
        lines = [[["VO_Kael_Fireball"], ["same", "card", "H"]], [["VO_Jaina_Fireball"], ["same", "character", 8]]]
        found = game({"A": [["play", lines]]}, heroes={"H": 88}, characters={"8": "Jaina", "88": "Kael'thas"})
        kael = {"id": "H", "name": "Kael'thas Sunstrider", "type": "HERO"}
        self.assertEqual(
            self.rows(found, card_type="SPELL", others=[kael]),
            [
                ("What heroes say", "Jaina", ["VO_Jaina_Fireball"]),
                ("What heroes say", "Kael'thas", ["VO_Kael_Fireball"]),
            ],
        )
        self.assertEqual(
            self.rows_of(kael),
            [("When playing certain cards", "A Card", ["VO_Kael_Fireball"])],
        )

    def test_a_hero_without_a_name_is_found_by_the_clips_name(self):
        lines = [[["VO_HERO_05at_Beast_Trigger_Tracking_01"], ["same", "character", 364]]]
        lines += [[["VO_HERO_99_Trigger_Tracking_01"], ["same", "character", 999]]]
        beast = {"id": "HERO_05at", "name": "Beast", "type": "HERO"}
        nobody = {"id": "HERO_01", "name": "Nobody", "type": "HERO"}
        found = game({"A": [["play", lines]]})
        self.assertEqual(self.labels(found, card_type="SPELL", others=[beast, nobody]), ["Beast", "Hero"])
        self.assertEqual([label for _, label, _ in self.rows_of(beast)], ["A Card"])
        self.assertEqual(self.sounds.of(nobody), [])

    def test_a_hero_gets_the_groups_of_what_heroes_say(self):
        moments = [("emote 17", "mana"), ("emote 10", "t1"), ("emote 11", "t2"), ("emote 1", "hi")]
        moments += [("announcer 1", "name"), ("attack", "charge"), ("emote 42", "shh"), ("emote 99", "new")]
        moments += [("emote 30", "lunar")]
        self.assertEqual(
            [row[:2] for row in self.rows(game({"A": [one(*moment) for moment in moments]}), card_type="HERO")],
            [
                ("Sounds", "Attack"),
                ("Emotes", "Greetings"),
                ("During a match", "Announcer"),
                ("During a match", "Thinking 1"),
                ("During a match", "Thinking 2"),
                ("Holidays", "Lunar New Year"),
                ("Error messages", "Not enough mana"),
            ],
        )
        self.assertEqual(self.sounds.unknown, {"emote 99": 1})

    def test_a_hero_who_only_says_wow_at_fireworks_says_it_once(self):
        wow = [one("emote 33", "wow"), one("emote 33", "wow"), one("emote 35", "wow"), one("emote 36", "boom")]
        self.assertEqual(self.labels(game({"A": wow}), card_type="HERO"), ["Wow", "Fireworks"])

    def test_the_start_against_someone(self):
        lines = [[["start"]], [["garrosh"], ["other", "character", 10]]]
        found = game({"A": [["emote 8", lines]]}, characters={"10": "Garrosh"})
        self.assertEqual(self.labels(found, card_type="HERO"), ["Start of the game", "Start against Garrosh"])

    def test_lines_that_an_animation_plays_are_found_by_name(self):
        more = ["VO_OG_280_Male_OldGod_InPlay_02", "VO_OG_280_Male_OldGod_InPlay_01", "VO_OG_280_Male_OldGod_Play_02"]
        found = game({"OG_280": [one("play", "VO_OG_280_Male_OldGod_Play_01")]}, *more, "OG_280_Whoosh")
        self.assertEqual(self.labels(found, "OG_280"), ["Play", "Special line 1", "Special line 2"])

    def test_effects_are_found_by_name_only_for_a_silent_card(self):
        more = ["ETC_085_SymphonyofSins_Sound", "ETC_085_SymphonyofSins_Music"]
        self.assertEqual(self.labels(game({}, *more), "ETC_085", "SPELL"), ["Music", "Effect"])
        self.assertEqual(self.labels(game({"ETC_085": [one("play", "x")]}, *more), "ETC_085", "SPELL"), ["Play"])

    def test_a_clip_belongs_to_the_longest_card_id_that_fits(self):
        ids = {i.lower(): i for i in ("BE_1", "BE_12", "HERO_01", "HERO_01cb", "EX1_116")}
        names = ["VO_BE_12_X_Play_01", "BE_1_Play", "vo_hero_01CB_Attack", "VO_BE_123_X_Play", "Barnes_Impact", "BE_12"]
        self.assertEqual([b.card_in(name, ids) for name in names], ["BE_12", "BE_1", "HERO_01cb", None, None, None])

    def test_a_sound_that_cannot_be_fetched_is_left_out(self):
        found = game({"A": [one("play", "Good"), one("death", "Lost")]})
        for sound in found["sounds"].values():
            if sound[0] == "Lost":
                del sound[1:]
        self.assertEqual(self.labels(found), ["Play"])

    def test_silence_gets_no_row(self):
        death = [[["Death"]], [["NullSilence"], ["self", "tag", b.SILENCED]]]
        found = game({"A": [one("play", "NullSilence", "Play"), ["death", death]]})
        self.assertEqual(self.labels(found), ["Play", "Death"])

    def test_a_card_without_sounds_gets_no_rows(self):
        self.assertEqual(self.rows(game({})), [])


class Build(unittest.TestCase):
    def card(self, id, set="BE", **more):
        card = {"id": id, "name": id, "set": set, "cardClass": "MAGE", "type": "MINION", "rarity": "RARE", "cost": 2}
        return card | {"attack": 3, "health": 4} | more

    def test_sets_are_merged_skipped_and_ordered(self):
        cards = [
            self.card("OLD", "EXPERT1"),
            self.card("LEG", "LEGACY"),
            self.card("V", "VANILLA"),
            self.card("H", "HERO_SKINS", type="HERO"),
            self.card("NEW", "BE"),
        ]
        index, unknown, _ = b.build(cards, TABLE, "2026-12-24", SILENT, PLAIN)
        self.assertEqual([(s["id"], s["count"]) for s in index["sets"]], [("BE", 1), ("LEGACY", 2), ("HERO_SKINS", 1)])
        self.assertNotIn("V", [c["id"] for c in index["cards"]])
        self.assertEqual(unknown, [])

    def test_a_brand_new_set_comes_first_with_a_readable_name(self):
        index, unknown, _ = b.build([self.card("A"), self.card("Z", "FROZEN_LAKE")], TABLE, "2027-03-01", SILENT, PLAIN)
        new = {"id": "FROZEN_LAKE", "name": "Frozen Lake", "year": 2027, "group": "standard", "count": 1}
        self.assertEqual(index["sets"][0], new)
        self.assertEqual(unknown, ["FROZEN_LAKE"])

    def test_core_copies_are_marked(self):
        cards = [self.card("EX1_116", "LEGACY"), self.card("CORE_EX1_116", "CORE"), self.card("CORE_NEW", "CORE")]
        index, _, _ = b.build(cards, TABLE, "2026-12-24", SILENT, PLAIN)
        self.assertEqual([c["id"] for c in index["cards"] if c.get("copy")], ["CORE_EX1_116"])

    def test_multi_class_cards_keep_every_class(self):
        index, _, _ = b.build([self.card("M", classes=["DRUID", "MAGE"])], TABLE, "2026-12-24", SILENT, PLAIN)
        self.assertEqual(index["cards"][0]["classes"], ["DRUID", "MAGE"])

    def test_attack_and_health_are_what_is_printed_on_the_card(self):
        cards = [
            self.card("Doomsayer", attack=0, health=7),
            {"id": "Axe", "name": "Axe", "set": "BE", "type": "WEAPON", "attack": 3, "durability": 2},
            {"id": "Mace", "name": "Mace", "set": "BE", "type": "WEAPON", "attack": 4, "durability": 0, "health": 3},
            self.card("Built by players", cost=0, attack=0, health=0),
            {"id": "Tavern", "name": "Tavern", "set": "BE", "type": "LOCATION", "health": 3},
            {"id": "Deathwing", "name": "Deathwing", "set": "BE", "type": "HERO", "health": 30, "armor": 5},
            {"id": "Fireball", "name": "Fireball", "set": "BE", "type": "SPELL"},
        ]
        index, _, _ = b.build(cards, TABLE, "2026-12-24", SILENT, PLAIN)
        self.assertEqual(
            {c["id"]: (c.get("attack"), c.get("health")) for c in index["cards"]},
            {
                "Doomsayer": (0, 7),
                "Axe": (3, 2),
                "Mace": (4, 3),
                "Built by players": (None, None),
                "Tavern": (None, 3),
                "Deathwing": (None, None),
                "Fireball": (None, None),
            },
        )

    def test_the_newest_cards_come_first(self):
        cards = [self.card("Old", dbfId=9), self.card("New", dbfId=120_000), self.card("Skin", "HERO_SKINS", dbfId=700)]
        index, _, _ = b.build(cards, TABLE, "2026-12-24", SILENT, PLAIN)
        self.assertEqual([c["id"] for c in index["cards"]], ["New", "Skin", "Old"])

    def test_card_text_is_cleaned(self):
        for text, cleaned in {
            "[x]Deal $5 damage to all\nminions. Costs (1) less\nfor each Armor you have.": (
                "[x]Deal 5 damage to all\nminions. Costs (1) less\nfor each Armor you have."
            ),
            "<b>Deathrattle:</b>& Restore #8_Health.": "<b>Deathrattle:</b> Restore 8\u00a0Health.",
            "<b>Taunt</b>\n <b>Battlecry:</b> <b>Herald</b> {0}.": "<b>Taunt</b>\n<b>Battlecry:</b> <b>Herald</b>.",
            "Summon a{1} {0} Silver\nHand Recruit.": "Summon a Silver\nHand Recruit.",
            "Reduce its\nCost by ({1}).": "Reduce its\nCost by (X).",
            "<b>{0}, {1}</b>\nSwap both.": "Swap both.",
            "Plunder the enemy!0 <i>({0} left!)</i>0 <i>(Ready!)</i>": "Plunder the enemy!",
            "Every turn, draw.\n@<i>({0} left!)</i>@<i>(Ready!)</i>": "Every turn, draw.",
            "<b>Battlecry:</b> ??? <i>Really?</I>": "<b>Battlecry:</b> ??? <i>Really?</i>",
            "Written as\\ntwo lines": "Written as\ntwo lines",
            "[x]After a spell,\n summon  a\n__Trogg_": "[x]After a spell,\nsummon a\n\u00a0\u00a0Trogg\u00a0",
            "Rock \\& Roll & more": "Rock & Roll & more",
            "[x] ": None,
        }.items():
            self.assertEqual(b.card_text({"text": text}), cleaned)
        self.assertEqual(b.card_text({"text": "Summon {0}.", "collectionText": "Summon a Golem."}), "Summon a Golem.")
        self.assertEqual(b.card_text({"text": "Choose twice.", "collectionText": "{0} or {1}."}), "Choose twice.")

    def test_two_classes_are_listed_from_left_to_right(self):
        for names, expected in {
            ("MAGE", "DRUID"): ["DRUID", "MAGE"],
            ("HUNTER", "MAGE"): ["MAGE", "HUNTER"],
            ("DEMONHUNTER", "WARRIOR"): ["WARRIOR", "DEMONHUNTER"],
            ("ROGUE", "MAGE", "DRUID"): ["ROGUE", "MAGE", "DRUID"],
            ("NEW", "MAGE"): ["NEW", "MAGE"],
        }.items():
            self.assertEqual(b.classes({"classes": list(names)}), expected)
        self.assertEqual([b.classes({"cardClass": "MAGE"}), b.classes({})], [["MAGE"], ["NEUTRAL"]])
        self.assertLessEqual({name for pair in b.RIGHT_TO_LEFT for name in pair}, set(b.LEFT_TO_RIGHT))

    def test_what_kind_of_card_it_is(self):
        cards = [
            self.card("Both", races=["DRAGON", "UNDEAD"], text="Hi."),
            self.card("Fireball", type="SPELL", spellSchool="FIRE"),
            self.card("Plain"),
            self.card("Deathwing", type="HERO", armor=5),
        ]
        found = game({}, runes={"Plain": {"Unholy": 1, "Blood": 2}})
        index, _, _ = b.build(cards, TABLE, "2026-12-24", found, PLAIN)
        about = {c["id"]: [c.get(k) for k in ("kinds", "runes", "armor", "text")] for c in index["cards"]}
        self.assertEqual(
            about,
            {
                "Both": [["DRAGON", "UNDEAD"], None, None, "Hi."],
                "Fireball": [["FIRE"], None, None, None],
                "Plain": [None, "2 Blood, 1 Unholy", None, None],
                "Deathwing": [None, None, 5, None],
            },
        )

    def test_each_set_gets_only_its_own_art(self):
        def look(*numbers):
            main, mask, texture, flow = numbers
            return {
                "main": main,
                "mask": mask,
                "layers": [{}, {"texture": texture, "flow": flow, "mask": [0, 1, 0, 0]}],
            }

        art = {
            "version": "37",
            "servers": ["https://a/"],
            "files": [["aa11", 10], ["bb22", 20], ["cc33", 30]],
            "textures": [[0, 1], [2, 2], [1, 3], [2, 4], [0, 5]],
            "cards": {
                "A": {"golden": look(4, 1, 3, 1), "signature": {"main": 3}},
                "B": {"golden": {"main": 0, "effects": [{"texture": 2}, {}]}},
            },
        }
        cards = [self.card("A"), self.card("B", "LEGACY"), self.card("C")]
        index, _, _ = b.build(cards, TABLE, "2026-12-24", SILENT, art)
        self.assertEqual([c.get("versions") for c in index["cards"]], [["golden", "signature"], ["golden"], None])
        texts = b.add_art(index, art)
        marks = {s["id"]: s["art"] for s in index["sets"]}
        self.assertEqual(marks, {code: hashlib.sha1(text.encode()).hexdigest()[:12] for code, text in texts.items()})
        files = {code: json.loads(text) for code, text in texts.items()}
        self.assertEqual(files.keys(), {"BE", "LEGACY"})
        self.assertEqual(
            files["BE"],
            {
                "version": "37",
                "servers": ["https://a/"],
                "textures": [[0, 5], [1, 2], [1, 4]],
                "files": [{"key": "aa11", "start": 10}, {"key": "cc33", "start": 30}],
                "cards": {"A": {"golden": look(0, 1, 2, 1), "signature": {"main": 2}}},
            },
        )
        self.assertEqual(files["LEGACY"]["cards"], {"B": {"golden": {"main": 0, "effects": [{"texture": 1}, {}]}}})

    def test_the_file_for_whole_cards(self):
        cards = {"A": {"mark": 1, "traits": ["elite"]}, "B": {}, "GONE": {"mark": 2}}
        frames = {"version": "37", "files": [["aa11", 10]], "cards": cards, "frames": {"MINION": {"normal": {}}}}
        index, _, _ = b.build([self.card("A"), self.card("B")], TABLE, "2026-12-24", SILENT, PLAIN)
        text = b.add_frames(index, frames)
        self.assertEqual(index["frames"], hashlib.sha1(text.encode()).hexdigest()[:12])
        expected = {"files": [{"key": "aa11", "start": 10}], "cards": {"A": cards["A"]}}
        self.assertEqual(json.loads(text), frames | expected)
        frames["frames"] |= dict.fromkeys(["HERO", "LOCATION", "SPELL", "WEAPON"], {"normal": {}, "golden": {}})
        index["cards"][1]["type"] = "SOMETHING_NEW"
        problems = ["no golden frame for a minion", "no diamond frame for a minion"]
        self.assertEqual(b.check_frames(index, frames), [*problems, "only 1 cards with the icon of their set"])

    def test_the_file_for_models(self):
        models = {"version": "37", "files": [["aa11", 10]], "cards": {"A": 1, "GONE": 0}, "models": [{}, {}]}
        art = PLAIN | {"cards": {"A": {"golden": {}}}}
        index, _, _ = b.build([self.card("A"), self.card("B")], TABLE, "2026-12-24", SILENT, art)
        text = b.add_models(index, models)
        self.assertEqual(index["models"], hashlib.sha1(text.encode()).hexdigest()[:12])
        self.assertEqual(json.loads(text), models | {"files": [{"key": "aa11", "start": 10}], "cards": {"A": 1}})
        versions = {card["id"]: card.get("versions") for card in index["cards"]}
        self.assertEqual(versions, {"A": ["golden", "diamond"], "B": None})
        self.assertEqual(b.check_models(index), ["only 1 diamond cards"])

    def test_flavor_text_is_cleaned(self):
        self.assertEqual(b.clean("[x]One\n<i>two</i>\u00a0three "), "One two three")
        self.assertIsNone(b.clean("  "))

    def test_a_thin_index_is_refused(self):
        index, _, _ = b.build([self.card("A")], TABLE, "2026-12-24", SILENT, PLAIN)
        nothing = [f"only 0 cards with {what}" for what in ("sounds", "text", "golden art")]
        self.assertEqual(b.check(index), ["only 1 cards", *nothing])
        index, _, _ = b.build([self.card("A", health=None)], TABLE, "2026-12-24", SILENT, PLAIN)
        self.assertIn("minions without their numbers", b.check(index))
        index["cards"][0] |= {"type": "WEAPON", "attack": 3, "health": 0, "versions": ["signature"]}
        self.assertIn("weapons without their numbers", b.check(index))
        self.assertIn("only 0 cards with golden art", b.check(index))


class SetTable(unittest.TestCase):
    def test_every_row_is_usable(self):
        table = json.loads(pathlib.Path(b.SETS_FILE).read_text())
        for code, row in table.items():
            if "into" in row:
                self.assertIn("name", table[row["into"]], code)
            elif not row.get("skip"):
                self.assertIn(row["group"], ("standard", "wild", "heroes"), code)
                self.assertGreater(row["year"], 2013, code)


class GameFiles(unittest.TestCase):
    """Where the game keeps the sounds of the cards in the list."""

    def build(self, *clips):
        found = {
            "version": "37.2.2.1",
            "servers": ["https://one/", "https://two/"],
            "casts": {},
            "cards": {"A": [one("play", clip) for clip in clips]},
            "heroes": {},
            "characters": {},
            "names": {},
            "runes": {},
            "files": [["aa11", 0], ["bb22", 500], ["cc33", 900]],
            "headers": {"7": "c2V2ZW4=", "8": "ZWlnaHQ="},
            "sounds": {
                "0" * 32: ["Other", 8, 0, 1, 1],
                "1" * 32: ["VO_Play", 7, 2, 100, 20],
                "2" * 32: ["Roar", 0, 1, 300, 40, 5, 60, 40, 80],
                "3" * 32: ["Roar", 0, 2, 700, 30],
            },
        }
        return b.build([{"id": "A", "name": "A", "set": "BE"}], TABLE, "2026-12-24T12:00:00Z", found, PLAIN)[0]

    def test_only_what_the_cards_use(self):
        game = self.build("1" * 32)["game"]
        self.assertEqual(game["sounds"], "VO_Play\t0 100 20")
        self.assertEqual(game["files"], [{"key": "cc33", "start": 900}])
        self.assertEqual(game["headers"], {"7": "c2V2ZW4="})
        self.assertEqual((game["version"], game["servers"]), ("37.2.2.1", ["https://one/", "https://two/"]))

    def test_each_sound_gets_a_line_and_a_name_of_its_own(self):
        index = self.build("1" * 32, "2" * 32, "3" * 32)
        two, three = "Roar " + "2" * 32, "Roar " + "3" * 32
        self.assertEqual(index["cards"][0]["sounds"], f"0\tPlay\tVO_Play\t{two}\t{three}")
        lines = [f"{two}\t0 300 40 5 60 40 80", f"{three}\t1 700 30", "VO_Play\t1 100 20"]
        self.assertEqual(index["game"]["sounds"].split("\n"), lines)
        self.assertEqual([file["key"] for file in index["game"]["files"]], ["bb22", "cc33"])


if __name__ == "__main__":
    unittest.main()
