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


def main(*files):
    return {"mainSounds": [f + ".ogg" for f in files]}


def random(*files):
    return {"randomSounds": [{"weight": 1, "sound": f + ".ogg"} for f in files]}


def rows(audio, is_hero=False):
    return [(b.GROUPS[r["g"]], r["l"], r["f"]) for r in b.card_sounds(audio, is_hero)]


class CardSounds(unittest.TestCase):
    def test_a_minion_gets_play_attack_death_then_music(self):
        audio = {
            "BASIC_play": {"Play": main("VO_EX1_116_Play_01"), "MusicStinger": main("Leeroy")},
            "BASIC_attack": {"Attack": main("VO_EX1_116_Attack_02")},
            "BASIC_death": {"Death": main("VO_EX1_116_Death_03")},
        }
        self.assertEqual(
            rows(audio),
            [
                ("Sounds", "Play", ["VO_EX1_116_Play_01"]),
                ("Sounds", "Attack", ["VO_EX1_116_Attack_02"]),
                ("Sounds", "Death", ["VO_EX1_116_Death_03"]),
                ("Sounds", "Music", ["Leeroy"]),
            ],
        )

    def test_music_is_found_by_file_name_too(self):
        audio = {"BASIC_play": {"X_Stinger": main("X_Stinger"), "VO_X": main("VO_X")}}
        self.assertEqual([r[1] for r in rows(audio)], ["Play", "Music"])

    def test_music_under_attack_or_death_is_left_out(self):
        audio = {"BASIC_death": {"S": main("X_Stinger"), "VO": main("VO_Death")}}
        self.assertEqual(rows(audio), [("Sounds", "Death", ["VO_Death"])])

    def test_an_underlay_plays_with_the_voice(self):
        audio = {"BASIC_attack": {"Attack": main("VO_A"), "Attack_Underlay": main("Roar")}}
        self.assertEqual(rows(audio), [("Sounds", "Attack", ["VO_A", "Roar"])])

    def test_random_lines_each_get_a_numbered_row(self):
        audio = {"BASIC_play": {"Play": random("VO_1", "VO_2"), "PlayUnderlay": random("laugh_1", "laugh_2")}}
        self.assertEqual(rows(audio), [("Sounds", "Play 1", ["VO_1"]), ("Sounds", "Play 2", ["VO_2"])])

    def test_a_heros_reaction_to_a_spell_is_its_own_row(self):
        audio = {"BASIC_play": {"a": main("VO_HERO_09k_Female_Draenei_TRIGGER_MIND_CONTROL_01")}}
        self.assertEqual([r[1] for r in rows(audio)], ["Hero's line"])

    def test_no_audio_means_no_rows(self):
        self.assertEqual(rows(None), [])
        self.assertEqual(rows({"BASIC_play": {"Play": {"mainSounds": None}}}), [])


class HeroLines(unittest.TestCase):
    def test_labels_across_the_naming_styles(self):
        cases = {
            "GAMEPLAY_EMOTE_HERO_01_GREETINGS": ("Emotes", "Greetings"),
            "VO_HERO_03a_WELL_PLAYED_07": ("Emotes", "Well played"),
            "VO_JainaDeathknight_Female_Human_WellPlayed_01": ("Emotes", "Well played"),
            "VO_CATA_190h_Male_Dragon_LowCards_01": ("During a match", "Running low on cards"),
            "GAMEPLAY_EMOTE_HERO_01_TIMER": ("During a match", "Running out of time"),
            "VO_CATA_190h_Male_Dragon_Time_01": ("During a match", "Running out of time"),
            "VO_HERO_09_Male_Human_MIRROR_START_01": ("During a match", "Start against the same hero"),
            "VO_HERO_09_Male_Human_Start_01": ("During a match", "Start of the game"),
            "GAMEPLAY_EMOTE_HERO_01_EVENT_LUNAR_NEW_YEAR": ("Holidays", "Lunar New Year"),
            "VO_HERO_01_HAPPY_NEW_YEAR_20": ("Holidays", "New Year"),
            "GAMEPLAY_EMOTE_HERO_01_ERROR_NEED_MANA": ("Error messages", "Not enough mana"),
        }
        for name, (group, label) in cases.items():
            self.assertEqual(b.hero_line(name), (b.GROUPS.index(group), label), name)

    def test_disabled_lines_are_left_out(self):
        self.assertIsNone(b.hero_line("GAMEPLAY_EMOTE_HERO_01_GREETINGS_DISABLED"))

    def test_an_unknown_line_still_gets_a_label(self):
        self.assertEqual(b.hero_line("VO_HERO_09_Male_Human_Emote_01"), (b.OTHER, "Extra line"))

    def test_thinking_lines_are_numbered_and_emotes_come_first(self):
        audio = {
            "VO_HERO_01_THINK1_12": {"a": main("t1")},
            "VO_HERO_01_THINK2_13": {"a": main("t2")},
            "VO_HERO_01_Greetings_01": {"a": main("g")},
        }
        self.assertEqual([r[1] for r in rows(audio, True)], ["Greetings", "Thinking 1", "Thinking 2"])


class Build(unittest.TestCase):
    def card(self, id, set="BE", **more):
        return {"id": id, "name": id, "set": set, "cardClass": "MAGE", "type": "MINION", "rarity": "RARE", "cost": 2, **more}

    def test_sets_are_merged_skipped_and_ordered(self):
        cards = [
            self.card("OLD", "EXPERT1"),
            self.card("LEG", "LEGACY"),
            self.card("V", "VANILLA"),
            self.card("H", "HERO_SKINS", type="HERO"),
            self.card("NEW", "BE"),
        ]
        index, unknown = b.build(cards, {}, TABLE, "2026-12-24")
        self.assertEqual([(s["id"], s["count"]) for s in index["sets"]], [("BE", 1), ("LEGACY", 2), ("HERO_SKINS", 1)])
        self.assertNotIn("V", [c["id"] for c in index["cards"]])
        self.assertEqual(unknown, [])

    def test_a_brand_new_set_comes_first_with_a_readable_name(self):
        index, unknown = b.build([self.card("A"), self.card("Z", "FROZEN_LAKE")], {}, TABLE, "2027-03-01")
        self.assertEqual(index["sets"][0], {"id": "FROZEN_LAKE", "name": "Frozen Lake", "year": 2027, "group": "standard", "count": 1})
        self.assertEqual(unknown, ["FROZEN_LAKE"])

    def test_core_copies_are_marked(self):
        index, _ = b.build([self.card("EX1_116", "LEGACY"), self.card("CORE_EX1_116", "CORE"), self.card("CORE_NEW", "CORE")], {}, TABLE, "2026-12-24")
        self.assertEqual([c["id"] for c in index["cards"] if c.get("copy")], ["CORE_EX1_116"])

    def test_multi_class_cards_keep_every_class(self):
        index, _ = b.build([self.card("M", classes=["DRUID", "MAGE"])], {}, TABLE, "2026-12-24")
        self.assertEqual(index["cards"][0]["classes"], ["DRUID", "MAGE"])

    def test_flavor_text_is_cleaned(self):
        self.assertEqual(b.clean("[x]One\n<i>two</i>\u00a0three "), "One two three")
        self.assertIsNone(b.clean("  "))

    def test_a_thin_index_is_refused(self):
        index, _ = b.build([self.card("A")], {}, TABLE, "2026-12-24")
        self.assertIn("only 1 cards", b.check(index))


class SetTable(unittest.TestCase):
    def test_every_row_is_usable(self):
        table = json.loads(pathlib.Path(b.SETS_FILE).read_text())
        for code, row in table.items():
            if "into" in row:
                self.assertIn("name", table[row["into"]], code)
            elif not row.get("skip"):
                self.assertIn(row["group"], ("standard", "wild", "heroes"), code)
                self.assertGreater(row["year"], 2013, code)


class NamedSounds(unittest.TestCase):
    """Sounds for cards that only the game itself has so far. The names are real ones."""

    def rows(self, names, card_type="MINION"):
        return [(b.GROUPS[r["g"]], r["l"], r["f"]) for r in b.named_sounds(names, card_type)]

    def test_a_voiced_minion(self):
        names = [
            "BE_004_RajhSuConstruct_Stinger",
            "BE_004_RajhSunConstruct_CustomSummon",
            "VO_BE_004_Male_Anubisath_Attack_01",
            "VO_BE_004_Male_Anubisath_Death_01",
            "VO_BE_004_Male_Anubisath_Play_01",
        ]
        self.assertEqual([r[1] for r in self.rows(names)], ["Play", "Attack", "Death", "Music"])
        self.assertEqual(self.rows(names)[0][2], ["VO_BE_004_Male_Anubisath_Play_01"])

    def test_a_minion_that_only_growls(self):
        names = ["BE_171_ PrimusOfPower_Attack", "BE_171_ PrimusOfPower_Death", "BE_171_ PrimusOfPower_Play"]
        self.assertEqual([r[1] for r in self.rows(names)], ["Play", "Attack", "Death"])

    def test_extra_lines_are_numbered(self):
        names = [f"VO_BE_227_Female_VoidElf_Trigger_0{i}" for i in (2, 1)] + ["VO_BE_227_Female_VoidElf_Play_01"]
        self.assertEqual([r[1] for r in self.rows(names)], ["Play", "Special line 1", "Special line 2"])

    def test_spells_and_locations_show_their_effects(self):
        self.assertEqual([r[1] for r in self.rows(["ETC_208_StranglethornForever_Music"], "SPELL")], ["Music"])
        names = ["BE_780_UldirQuarantine_BloodRune", "BE_780_UldirQuarantine_Frost Rune"]
        self.assertEqual([r[1] for r in self.rows(names, "LOCATION")], ["Effect 1", "Effect 2"])

    def test_a_spell_leaves_out_the_minion_it_summons(self):
        self.assertEqual(self.rows(["EVENT_1_Robot_Play", "EVENT_1_Robot_Death"], "SPELL"), [])

    def test_a_hero_gets_the_usual_groups(self):
        names = [
            "VO_HERO_01cb_X_Demon_ERROR_PLAY_01",
            "VO_HERO_01cb_X_Demon_ERROR_MINION_ATTACKED_01",
            "VO_HERO_01cb_X_Demon_Attack_01",
            "VO_HERO_01cb_X_Demon_MIRROR_GREETINGS_01",
            "VO_HERO_01cb_X_Demon_Greetings_01",
            "VO_HERO_01cb_X_Demon_Trigger_Starfire_01",
        ]
        self.assertEqual(
            [r[:2] for r in self.rows(names, "HERO")],
            [
                ("Sounds", "Attack"),
                ("Emotes", "Greetings"),
                ("During a match", "Greeting the same hero"),
                ("Error messages", "Can't play that"),
                ("Error messages", "Minion already attacked"),
                ("Other lines", "Trigger starfire"),
            ],
        )

    def test_names_go_to_the_longest_card_id_that_fits(self):
        ids = ["BE_1", "BE_12", "HERO_01", "HERO_01cb", "EX1_116"]
        names = ["VO_BE_12_X_Play_01", "BE_1_Play", "vo_hero_01CB_Attack", "VO_BE_123_X_Play", "Barnes_Impact", "BE_12"]
        self.assertEqual(
            b.names_by_card(names, ids),
            {"BE_12": ["VO_BE_12_X_Play_01"], "BE_1": ["BE_1_Play"], "HERO_01cb": ["vo_hero_01CB_Attack"]},
        )

    def test_they_only_fill_gaps(self):
        cards = [{"id": "BE_1", "name": "A", "set": "BE"}, {"id": "BE_2", "name": "B", "set": "BE"}]
        known = {"BE_1": {"audio2": {"BASIC_play": {"Play": main("Known")}}}}
        game = {"version": "1", "servers": [], "bundles": [], "headers": {}, "sounds": {"BE_1_A_Play": None, "BE_2_B_Play": None}}
        index, _ = b.build(cards, known, TABLE, "2026-12-24T12:00:00Z", game=game)
        self.assertEqual([c["sounds"][0]["f"] for c in index["cards"]], [["Known"], ["BE_2_B_Play"]])


class GameFiles(unittest.TestCase):
    """Where the game keeps the sounds of the cards in the list."""

    GAME = {
        "version": "37.2.2.1",
        "servers": ["https://one/", "https://two/"],
        "bundles": [["aa11", 0], ["bb22", 500], ["cc33", 900]],
        "headers": {"7": "c2V2ZW4=", "8": "ZWlnaHQ="},
        "sounds": {
            "Other": [8, 0, 1, 1],
            "VO_Play": [7, 2, 100, 20],
            "roar": [0, 1, 300, 40, 5, 60, 40, 80],
            "Lost": None,
        },
    }

    def build(self, *files):
        cards = [{"id": "A", "name": "A", "set": "BE"}]
        audio = {"BASIC_play": {f"Play{i}": main(f) for i, f in enumerate(files)}}
        return b.build(cards, {"A": {"audio2": audio}}, TABLE, "2026-12-24T12:00:00Z", game=self.GAME)[0]

    def test_only_what_the_cards_use(self):
        game = self.build("VO_Play", "Lost", "Gone")["game"]
        self.assertEqual(game["sounds"], "VO_Play\t0 100 20")
        self.assertEqual(game["files"], [{"key": "cc33", "start": 900}])
        self.assertEqual(game["headers"], {"7": "c2V2ZW4="})
        self.assertEqual((game["version"], game["servers"]), ("37.2.2.1", ["https://one/", "https://two/"]))

    def test_names_match_in_any_case(self):
        game = self.build("Roar")["game"]
        self.assertEqual(game["sounds"], "Roar\t0 300 40 5 60 40 80")
        self.assertEqual(game["headers"], {})

    def test_each_sound_gets_a_line(self):
        self.assertEqual(self.build("VO_Play", "Roar")["game"]["sounds"], "Roar\t0 300 40 5 60 40 80\nVO_Play\t1 100 20")

    def test_a_list_that_misses_most_sounds_is_refused(self):
        self.assertIn("only 1 of 3 sounds found in the game", b.check(self.build("VO_Play", "Lost", "Gone")))
        self.assertNotIn("sounds", " ".join(b.check(self.build("VO_Play"))))

    def test_without_the_game_there_is_no_such_part(self):
        self.assertNotIn("game", b.build([{"id": "A", "name": "A", "set": "BE"}], {}, TABLE, "2026-12-24T12:00:00Z")[0])


if __name__ == "__main__":
    unittest.main()
