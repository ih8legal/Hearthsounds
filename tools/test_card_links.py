import unittest

import card_links as c

A, B, C, D = ("a" * 32, "b" * 32, "c" * 32, "d" * 32)


class File:
    """Stands in for UnityFile. `things` is {place: (fields of its scripts, places of its children)}."""

    def __init__(self, things=(), owners=(), scripts=(), trees=()):
        self._things, self._owners, self._scripts, self._trees = dict(things), dict(owners), scripts, dict(trees)

    def parts(self, place):
        return self._things.get(place, ([], []))[0]

    def children(self, place):
        return self._things.get(place, ([], []))[1]

    def owner(self, place):
        return self._owners.get(place)

    def tree(self, place):
        return self._trees[place]

    def scripts(self, names=None):
        return [tree for tree in self._scripts if names is None or tree["m_Name"] in names]


def source(place):
    return {"m_FileID": 0, "m_PathID": place}


def sound(clip, *random):
    return {"m_AudioClip": f"x.wav:{clip}" if clip else "", "m_RandomClips": [{"m_Clip": f"y.wav:{r}"} for r in random]}


class Maps(unittest.TestCase):
    def test_the_manifest(self):
        file = File(
            scripts=[
                {"m_Name": "cards_map", "map": {"keys": ["EX1_1"], "values": [f"EX1_1.prefab:{A}"]}},
                {
                    "m_Name": "base_assets_catalog",
                    "m_bundleNames": ["one.unity3d", "two.unity3d"],
                    "m_assets": [{"guid": A, "bundleId": 1}, {"guid": B, "bundleId": 0}],
                },
            ]
        )
        self.assertEqual(c.read_manifest(file), ({"EX1_1": A}, {A: "two.unity3d", B: "one.unity3d"}))

    def test_the_tables(self):
        def tag(card, tag, value=1, reference=0):
            return {"m_cardId": card, "m_tagId": tag, "m_tagValue": value, "m_isReferenceTag": reference}

        def card(row, name):
            return {"m_ID": row, "m_noteMiniGuid": name, "m_name": {"m_locValues": [f"{name}'s name ", "Auf Deutsch"]}}

        tags = [tag(1, 321), tag(2, 321, 0), tag(3, 321, reference=1), tag(2, 2839, 13), tag(99, 321)]
        tags += [tag(1, 2198, 2), tag(1, 2196), tag(3, 2197, 0), tag(1, 202, 5), tag(2, 202, 3)]
        file = File(
            scripts=[
                {"m_Name": "CARD", "m_Enabled": 1, "Records": [card(1, "EX1_1"), card(2, "HERO_04"), card(3, "TOKEN")]},
                {"m_Name": "CARD_TAG", "Records": tags},
                {"m_Name": "CHARACTER", "Records": [{"m_characterTagId": 13, "m_name": "Uther "}]},
                {"m_Name": "SHOP"},
            ]
        )
        tables = c.read_tables(file)
        self.assertEqual(tables.collectible, {"EX1_1"})
        self.assertEqual(tables.heroes, {"HERO_04": 13})
        self.assertEqual(tables.characters, {"13": "Uther"})
        self.assertEqual(tables.names["EX1_1"], "EX1_1's name")
        self.assertEqual(tables.runes, {"EX1_1": {"Unholy": 2, "Blood": 1}})
        self.assertEqual(tables.spells, {"EX1_1"})

    def test_what_changes_how_a_whole_card_looks(self):
        def tag(card, tag, value=1, reference=0):
            return {"m_cardId": card, "m_tagId": tag, "m_tagValue": value, "m_isReferenceTag": reference}

        def card(row, name, own=""):
            return {"m_ID": row, "m_noteMiniGuid": name, "m_watermarkTextureOverride": own}

        cards = [card(1, "A"), card(2, "B", "own.png"), card(3, "C"), card(4, "D"), card(5, "E"), card(6, "TOKEN")]
        tags = [tag(n, 321) for n in range(1, 6)] + [tag(1, 114), tag(1, 1720, 0), tag(3, 482), tag(3, 1720)]
        tags += [tag(2, 114, reference=1), tag(3, c.MARK_OF_SET, 8), tag(4, c.HIDE_MARK)]
        file = File(
            scripts=[
                {"m_Name": "CARD", "Records": cards},
                {"m_Name": "CARD_TAG", "Records": tags},
                {
                    "m_Name": "CARD_SET",
                    "Records": [
                        {"m_ID": 7, "m_cardWatermarkTexture": "seven.png"},
                        {"m_ID": 8, "m_cardWatermarkTexture": "eight.png"},
                        {"m_ID": 9, "m_cardWatermarkTexture": ""},
                    ],
                },
                {
                    "m_Name": "CARD_SET_TIMING",
                    "Records": [{"m_cardId": n, "m_cardSetId": s} for n, s in [(1, 9), (1, 7), (2, 7), (3, 7), (4, 7)]],
                },
            ]
        )
        self.assertEqual(
            c.read_looks(file),
            {
                "A": {"traits": ["elite"], "mark": "seven.png"},
                "B": {"traits": [], "mark": "own.png"},
                "C": {"traits": ["tradeable", "GRIMY_GOONS"], "mark": "eight.png"},
                "D": {"traits": []},
                "E": {"traits": []},
            },
        )


class Definitions(unittest.TestCase):
    def test_every_moment_with_a_sound(self):
        def effect(*sounds):
            return {"m_SpellPath": f"Boom.prefab:{D}", "m_SoundSpellPaths": [f"S.prefab:{s}" for s in sounds]}

        card = {
            "m_PlayEffectDef": effect(A, B),
            "m_AttackEffectDef": effect(),
            "m_DeathEffectDef": effect(C),
            "m_TriggerEffectDefs": [effect(A), effect(), effect(B)],
            "m_AnnouncerLinePath": f"VO.prefab:{C}",
            "m_AnnouncerLineAfterVersusPath": "",
            "m_EmoteDefs": [
                {"m_emoteType": 8, "m_emoteSoundSpellPath": f"Start.prefab:{A}"},
                {"m_emoteType": 9, "m_emoteSoundSpellPath": ""},
            ],
        }
        self.assertEqual(
            c.read_definition(File({5: ([{"m_Other": 1}, card], [])}), 5),
            [
                ("play", A),
                ("play", B),
                ("death", C),
                ("trigger 1", A),
                ("trigger 3", B),
                ("announcer 1", C),
                ("emote 8", A),
            ],
        )


class Sounds(unittest.TestCase):
    """A sound prefab at 1, with clips on the things 2, 3 and 4 below it. Their audio sources are at 20, 30 and 40."""

    def read(self, script, *sounds):
        things = {1: ([script] if script else [], [2, 3, 4])}
        things |= {i: ([{"m_Other": 1}, s], []) for i, s in enumerate(sounds, 2)}
        return c.read_sound(File(things, {20: 2, 30: 3, 40: 4}), 1)

    def test_one_clip(self):
        script = {"m_Location": 2, "m_CardSoundData": {"m_AudioSource": source(20), "m_DelaySec": 0.5}}
        self.assertEqual(self.read(script, sound(A)), (False, [[[A]]]))

    def test_music(self):
        script = {"m_CardSoundData": {"m_AudioSource": source(20)}, "m_MusicStingerData": {}}
        self.assertEqual(self.read(script, sound(A)), (True, [[[A]]]))

    def test_the_game_picks_one_of_the_random_clips(self):
        script = {"m_CardSoundData": {"m_AudioSource": source(20)}}
        self.assertEqual(self.read(script, sound(A, B, C, B)), (False, [[[B, C]]]))

    def test_only_what_the_script_plays_counts(self):
        script = {"m_CardSoundData": {"m_AudioSource": source(30)}}
        self.assertEqual(self.read(script, sound(A), sound(B)), (False, [[[B]]]))

    def test_lines_for_a_certain_card_or_character(self):
        def line(place, card="", tag=0, value=0, side=4):
            who = {"m_CardId": card, "m_RequireTag": tag, "m_TagValue": value}
            return who | {"m_AudioSource": source(place), "m_SideToSearch": side, "m_ZonesToSearch": [2]}

        script = {
            "m_CardSoundData": {"m_AudioSource": source(20)},
            "m_CardSpecificVoDataList": [
                line(30, card="HERO_09"),
                line(40, tag=2839, value=513, side=3),
                line(0, card="X"),
            ],
        }
        self.assertEqual(
            self.read(script, sound(A), sound(B), sound(C)),
            (False, [[[A]], [[B], ["other", "card", "HERO_09"]], [[C], ["same", "character", 513]]]),
        )

    def test_a_condition_can_be_around_several_lines(self):
        script = {
            "m_CardSoundData": {"m_AudioSource": source(0)},
            "m_CardSpecificVoData": {
                "m_CardId": "EX1_323h",
                "m_SideToSearch": 5,
                "m_Lines": [{"m_AudioSource": source(20)}, {"m_AudioSource": source(30)}],
            },
        }
        who = ["any", "card", "EX1_323h"]
        self.assertEqual(self.read(script, sound(A), sound(B)), (False, [[[A], who], [[B], who]]))

    def test_a_line_for_when_the_card_itself_has_a_tag(self):
        silenced = {"m_AudioSource": source(30), "m_TagRequirements": [{"m_Tag": 188, "m_Value": 1}]}
        script = {"m_CardSoundData": {"m_AudioSource": source(20)}, "m_TagVoDataList": [silenced]}
        self.assertEqual(self.read(script, sound(A), sound(B)), (False, [[[A]], [[B], ["self", "tag", 188]]]))

    def test_a_script_can_play_nothing(self):
        self.assertEqual(self.read({"m_CardSoundData": {"m_AudioSource": source(0)}}, sound(A)), (False, []))

    def test_when_a_sound_starts_and_how_loud_it_is(self):
        def starts(script, volume=1.0):
            things = {1: ([{"m_Other": 1}, script], [2]), 2: ([sound(A, B, C)], [])}
            return c.read_starts(File(things, {20: 2}, trees={20: {"m_Volume": volume}}), 1)

        late = {"m_CardSoundData": {"m_AudioSource": source(20), "m_DelaySec": 0.20000000298}}
        self.assertEqual(starts(late), {B: [0.2, 1], C: [0.2, 1]})
        self.assertEqual(starts(late, 0.85), {B: [0.2, 0.85], C: [0.2, 0.85]})
        self.assertEqual(starts({"m_CardSoundData": {"m_AudioSource": source(20), "m_DelaySec": 0.0}}), {})
        self.assertEqual(starts({"m_CardSoundData": {"m_AudioSource": source(0)}}), {})

    def test_card_ids_are_written_the_same_way_everywhere(self):
        lines = [
            [[A]],
            [[B], ["other", "card", "Hero_02ak"]],
            [[C], ["any", "card", "GONE"]],
            [[D], ["same", "class", 2]],
        ]
        c.match_case(lines, ["HERO_02ak", "HERO_02"])
        self.assertEqual([line[1][2] for line in lines[1:]], ["HERO_02ak", "GONE", 2])

    def test_the_announcer_has_no_script(self):
        self.assertEqual(self.read(None, sound(A, B, C)), (False, [[[B, C]]]))
        self.assertEqual(self.read({"m_Fsm": {}}, sound(None), sound(D)), (False, [[[D]]]))


if __name__ == "__main__":
    unittest.main()
