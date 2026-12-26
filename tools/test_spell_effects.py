import unittest

import spell_effects as s
from playmaker import EVENT, FLOAT, OBJECT, OWNER
from test_game_frames import Things, link, placed, thing
from test_playmaker import packed

NONE = {"m_FileID": 0, "m_PathID": 0}
A, B = "a" * 32, "b" * 32


def machine(**states):
    """`states` are {name: ([actions], {event: next state})}. An action is (name, parameters). States with the names of
    what an effect can be told to do can be reached that way."""
    states = {name: {"does": does, "ways": onward} for name, (does, onward) in states.items()}
    return {
        "start": "Wait here",
        "ways": {name: name for name in states if name in s.FIRST},
        "states": states,
        "variables": {"Loud": 0.5},
    }


def effect(name="Effect", machine=None, wait=0, sounds=None, **parts):
    parts = {what: {"effect": ("", place)} | more for what, (place, more) in parts.items()}
    return "effect", {"name": name, "machine": machine, "wait": wait, "sounds": sounds or {}, "parts": parts}


def plays(clip, **more):
    return "AudioPlayClipAction", {"m_Sound": ("", clip)} | more


def waits(seconds, event="FINISHED"):
    return "Wait", {"time": seconds, "finishEvent": event}


STATE = ("SpellStateAction", {})


class Casts(unittest.TestCase):
    def heard(self, first, lengths=None, **more):
        """What is heard when an effect is played. Every thing's name says what it is, and all of them are in one file."""
        things = {("file", "first"): first} | {("file", name): found for name, found in more.items()}
        for clip in ("whoosh", "bang", "hum"):
            things["file", clip] = "sound", {"clips": [clip], "loud": 1}
        return s.cast(things, ("file", "first"), lambda name, inner: inner, lengths or {})

    def test_a_missile_flies_to_its_target_and_hits_it(self):
        missile = machine(
            Birth=([STATE, waits(0.2)], {"FINISHED": "Action"}), Action=([STATE, plays("whoosh")], {}), Death=([], {})
        )
        impact = machine(Death=([STATE, plays("bang", m_Volume=0.7, m_Delay=0.1)], {}))
        flies = {"m_PathDurationMin": 0.4, "m_PathDurationMax": 0.6}
        shot = effect(missile=("ball", flies), impact=("hit", {"m_SpawnDelaySecMin": 0, "m_SpawnDelaySecMax": 0.2}))
        heard = self.heard(shot, ball=effect(machine=missile), hit=effect(machine=impact))
        self.assertEqual(heard, [["whoosh", 0, 1], ["bang", 0.7, 0.7]])

    def test_the_rest_waits_for_the_effect_at_the_caster(self):
        hands = machine(
            Birth=([STATE, plays("hum"), waits(0.5)], {"FINISHED": "Glow"}),
            Glow=([waits(0.3)], {"FINISHED": "Idle"}),
            Idle=([STATE], {}),
            Action=([STATE, plays("whoosh")], {}),
        )
        area = machine(Action=([STATE, plays("bang")], {}))
        spell = effect(start=("hands", {}), area=("fire", {}), wait=0.1)
        found = self.heard(spell, hands=effect(machine=hands), fire=effect(machine=area))
        self.assertEqual(found, [["hum", 0, 1], ["bang", 0.9, 1], ["whoosh", 0.9, 1]])

    def test_but_it_doesnt_wait_for_long(self):
        hands = machine(Birth=([STATE, plays("hum"), waits(4)], {"FINISHED": "Idle"}), Idle=([STATE], {}))
        area = machine(Action=([plays("bang")], {}))
        found = self.heard(
            effect(start=("hands", {}), area=("fire", {})), hands=effect(machine=hands), fire=effect(machine=area)
        )
        self.assertEqual(found, [["hum", 0, 1], ["bang", s.AIMS, 1]])

    def test_the_effect_at_the_caster_is_over_when_the_missile_leaves(self):
        hum = "AudioPlaythroughAction", {"m_GameObject": 5}
        ends = "AudioVolumeFadeAction", {"m_GameObject": 5, "m_TargetVolume": 0, "m_FadeTime": 0.4}
        hands = machine(
            Birth=([STATE, hum, waits(1)], {"FINISHED": "Idle"}),
            Idle=([STATE], {}),
            Action=([STATE, plays("whoosh")], {}),
            Death=([STATE, ends], {}),
        )
        ball = machine(Birth=([STATE, waits(0.5)], {"FINISHED": "Action"}), Action=([STATE], {}))
        sounds = {5: {"clips": ["song"], "loud": 1, "volume": 1}}
        spell = effect(start=("hands", {}), missile=("ball", {}))
        for length, over in ((5, [1.9]), (1.5, [])):
            heard = self.heard(
                spell, {"song": length}, hands=effect(machine=hands, sounds=sounds), ball=effect(machine=ball)
            )
            self.assertEqual(heard, [["song", 0, 1, *over], ["whoosh", 1, 1]])

    def test_a_machine_takes_the_first_way_that_is_there(self):
        own = machine(
            Action=(
                [waits(2), waits(1, "FASTER"), ("iTweenMoveTo", {"time": 0.1, "finishEvent": "LOST"})],
                {"FASTER": "Next", "FINISHED": "Late"},
            ),
            Next=([("SetScale", {"everyFrame": True}), plays("bang")], {"FINISHED": "Late"}),
            Late=([plays("whoosh")], {}),
        )
        # What does something in every frame is never over, so the last state never comes.
        self.assertEqual(self.heard(effect(machine=own)), [["bang", 0, 1]])

    def test_without_an_event_a_state_is_over_when_all_of_it_is(self):
        action = [plays("bang"), ("AnimateFloat", {"animCurve": {"lasts": 0.75}}), waits(0.5, "")]
        own = machine(Action=(action, {"FINISHED": "Next"}), Next=([plays("whoosh")], {}))
        self.assertEqual(self.heard(effect(machine=own)), [["bang", 0, 1], ["whoosh", 0.75, 1]])

    def test_a_sound_can_say_when_the_machine_goes_on(self):
        through = "AudioPlaythroughAction", {"m_GameObject": 5, "m_VolumeScale": {"variable": "Loud"}}
        own = machine(Action=([through], {"FINISHED": "Next"}), Next=([plays("bang")], {}))
        sounds = {5: {"clips": ["song"], "loud": 1, "volume": 0.8}}
        self.assertEqual(
            self.heard(effect(machine=own, sounds=sounds), {"song": 2.5}), [["song", 0, 0.4], ["bang", 2.5, 1]]
        )

    def test_of_several_clips_it_is_the_first(self):
        chosen = (
            "AudioPlayRandomClipAction",
            {"m_Sounds": [("", "bang"), ("", "whoosh")], "m_MinVolume": 0.5, "m_MaxVolume": 0.7},
        )
        self.assertEqual(self.heard(effect(machine=machine(Action=([chosen], {})))), [["bang", 0, 0.6]])

    def test_two_parts_that_play_the_same_are_heard_once(self):
        own = machine(Action=([plays("bang", m_Volume=0.5), plays("bang", m_Volume=0.9)], {}))
        self.assertEqual(self.heard(effect(machine=own)), [["bang", 0, 0.9]])

    def test_a_machine_that_goes_in_circles_comes_to_an_end(self):
        own = machine(Action=([plays("bang"), waits(0.01)], {"FINISHED": "Action"}))
        self.assertEqual(self.heard(effect(machine=own)), [["bang", 0, 1]])
        self.assertEqual(self.heard(effect()), [])


class Reading(unittest.TestCase):
    def setUp(self):
        event = {"fsmEvent": {"name": "Action"}, "toState": "Go"}
        owner = {"ownerOption": 0, "gameObject": {"useVariable": 0, "name": "", "value": NONE}}
        sound = {"useVariable": 0, "name": "", "value": link(77, 1)}
        does = packed(
            ("m_ParentObject", OWNER, owner),
            ("m_Sound", 24, sound),
            ("m_Volume", FLOAT, {"useVariable": 1, "name": "Loud", "value": 0}),
            ("m_TemplateSource", OBJECT, NONE),
            ("m_FinishedEvent", EVENT, ""),
        )
        fsm = {
            "startState": "Wait here",
            "globalTransitions": [event],
            "states": [{"name": "Go", "transitions": []} | does],
        }
        fsm |= {"variables": {"floatVariables": [{"name": "Loud", "value": 0.5}], "categories": ["", "x"]}}
        info = {
            "m_Enabled": 1,
            "m_Prefab": link(30),
            "m_SpawnDelaySecMin": 1.0,
            "m_SpawnDelaySecMax": 2.0,
            "m_Location": 3,
        }
        spell = {"m_ImpactInfo": info, "m_StartInfo": info | {"m_Enabled": 0}, "m_ChainInfo": info | {"m_Prefab": NONE}}
        spell |= {"m_ActionInfo": {"m_StartDelayMin": 0, "m_StartDelayMax": 1}}
        chosen = {"m_AudioClip": "", "m_RandomClips": [{"m_Clip": f"one.wav:{A}"}, {"m_Clip": f"two.wav:{B}"}]}
        chosen |= {"m_RandomVolumeMin": 0.8, "m_RandomVolumeMax": 1.0}
        things = {
            1: thing("Spell", 2, 3, 4),
            2: placed(1, 6),
            3: ("MonoBehaviour", spell),
            4: ("MonoBehaviour", {"fsm": fsm}),
        }
        things |= {5: thing("Speaker", 6, 7, 8), 6: placed(5), 7: ("MonoBehaviour", chosen)}
        things |= {
            8: ("AudioSource", {"m_Volume": 0.5, "m_PlayOnAwake": 0}),
            9: ("AudioClip", {}),
            10: ("MonoBehaviour", {"m_GameObject": link(1)}),
        }
        self.file = Things(things, ["CAB-Sounds"], inside={A: 9})

    def test_an_effect(self):
        kind, found = s.read_things(self.file, {1})[1]
        self.assertEqual((kind, found["name"], found["wait"]), ("effect", "Spell", 0.5))
        self.assertEqual(
            found["parts"], {"impact": {"effect": ("", 30), "m_SpawnDelaySecMin": 1.0, "m_SpawnDelaySecMax": 2.0}}
        )
        self.assertEqual(found["sounds"], {5: {"clips": [A, B], "loud": 0.9, "volume": 0.5, "awake": False}})
        self.assertEqual((found["machine"]["ways"], found["machine"]["variables"]), ({"Action": "Go"}, {"Loud": 0.5}))
        [(name, given)] = found["machine"]["states"]["Go"]["does"]
        self.assertEqual((name, given["m_ParentObject"], given["m_Volume"]), ("Act", 1, {"variable": "Loud"}))
        self.assertEqual((given["m_Sound"], given["m_TemplateSource"]), (("cab-sounds", 77), None))

    def test_other_things_that_an_effect_refers_to(self):
        found = s.read_things(self.file, {7, 9, 10})
        self.assertEqual(found[7], ("sound", {"clips": [A, B], "loud": 0.9}))
        self.assertEqual((found[9], found[10][1]["name"]), (("clip", A), "Spell"))

    def test_what_has_to_be_loaded_to_hear_it(self):
        states = {
            "One": {"does": [("AudioPlayClipAction", {"m_Sound": ("", 1), "m_More": [("x", 2), None]})], "ways": {}}
        }
        states["Two"] = {"does": [("SetParent", {"to": ("", 3)})], "ways": {}}
        found = effect(machine={"states": states}, impact=(4, {}))[1]
        self.assertEqual(s.needed(found), [("", 4), ("", 1), ("x", 2)])
        things = {
            1: ("clip", A),
            2: ("clip", None),
            3: ("sound", {"clips": [B]}),
            4: effect(sounds={1: {"clips": ["c"]}}),
        }
        self.assertEqual(s.clips_of(things), {A, B, "c"})


if __name__ == "__main__":
    unittest.main()
