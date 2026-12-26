import unittest

import model_machine as mm
import model_motion as m
import playmaker
from test_model_motion import animation, key

LISTS = {"float": 15, "int": 16, "string": 18, "thing": 20, "curve": 22}


def fixed(value):
    return {"useVariable": 0, "name": "", "value": value}


def variable(name):
    return {"useVariable": 1, "name": name, "value": 0}


def curve(*points):
    return {"curve": {"m_Curve": [key(time, value, float("inf"), float("inf")) for time, value in points]}}


def state(name, *actions, to=()):
    """A state with actions like ("SetMaterialFloat", {"floatValue": ("float", fixed(1))})."""
    data = {"actionNames": [], "actionEnabled": [], "actionStartIndex": [], "paramName": []}
    data |= {"paramDataType": [], "paramDataPos": []} | {playmaker.LISTS[number]: [] for number in LISTS.values()}
    for action, given in actions:
        data["actionNames"].append("Some.Name.Space." + action.removesuffix(" off"))
        data["actionEnabled"].append(not action.endswith(" off"))
        data["actionStartIndex"].append(len(data["paramName"]))
        for what, (kind, value) in given.items():
            found = data[playmaker.LISTS[LISTS[kind]]]
            data["paramName"].append(what)
            data["paramDataType"].append(LISTS[kind])
            data["paramDataPos"].append(len(found))
            found.append(value)
    return {"name": name, "actionData": data, "transitions": [{"toState": other} for other in to]}


def plays(name):
    return "VATPlayAction", {"m_GameObject": ("thing", 1), "m_AnimName": ("string", fixed(name))}


def sets(name, value, piece=0, on=7):
    given = {"gameObject": ("thing", on), "materialIndex": ("int", fixed(piece)), "namedFloat": ("string", fixed(name))}
    return "SetMaterialFloat", given | {"floatValue": ("float", value)}


def starts(name, action="AnimatorPlayAction"):
    return action, {"m_GameObject": ("thing", 3), "m_StateName": ("string", fixed(name))}


def waits(seconds):
    return "Wait", {"time": ("float", fixed(seconds))}


RECORDING = {
    "VertexCount": 9,
    "RecordedFrameCount": 61,
    "OriginalFPS": 5,
    "AnimationSpeed": 2.0,
    "OriginalFrameCount": 61,
    "AnimationData": [
        {"name": "Idle", "frameRange": {"x": 1, "y": 40}},
        {"name": "Breakout", "frameRange": {"x": 42, "y": 60}},
    ],
}


class Machines(unittest.TestCase):
    def read(self, *states, variables=(), animations=None, recordings=((1, RECORDING),)):
        """The first state is the one that the machine starts with."""
        self.line = m.Timeline()
        listed = [{"name": name, "value": value} for name, value in variables]
        fields = {"variables": {"floatVariables": listed}, "states": states, "startState": states[0]["name"]}
        found = (animations or {}).get
        mm.read_machine(fields, lambda on: on, dict(recordings), lambda *asked: found(asked), self.line)

    def numbers(self, *times, piece=0):
        return [self.line.numbers(7, piece, time) for time in times]

    def test_a_variable_follows_its_curve_while_its_state_lasts(self):
        moves = {"floatVariable": ("float", variable("glow")), "animCurve": ("curve", curve((0, 1), (1, 3), (2, 5)))}
        idle = state("Idle", plays("Idle"), sets("_Glow", variable("glow")), ("AnimateFloat", moves))
        self.read(idle, state("Breakout", plays("Breakout")))
        # After that it stays like it was.
        self.assertEqual(self.numbers(0.5, 1.5, 3.9, 4.1, 5.9), [{"_Glow": n} for n in (1, 3, 5, 5, 5)])
        self.assertEqual((self.numbers(1, piece=1), self.line.idle), ([{}], [0, 4.2]))

    def test_a_curve_can_be_stretched(self):
        moves = {"floatVariable": ("float", variable("glow")), "animCurve": ("curve", curve((0, 0), (0.5, 2), (1, 4)))}
        moves["time"] = ("float", fixed(1.8))
        breakout = state("Breakout", plays("Breakout"), sets("_Glow", variable("glow")), ("AnimateFloatV2", moves))
        self.read(state("Idle", plays("Idle"), sets("_Glow", fixed(9))), breakout)
        self.assertEqual(self.numbers(1, 4.3, 5.2), [{"_Glow": n} for n in (9, 0, 2)])

    def test_what_a_state_in_passing_changes_stays(self):
        start = state(
            "INIT", sets("_Glow", fixed(0)), sets("_Other", variable("other")), sets("_Lost", fixed(1), on=None)
        )
        breakout = state("Breakout", plays("Breakout"), sets("_Glow", fixed(2)))
        self.read(start, state("Idle", plays("Idle")), breakout, variables=[("other", 5)])
        self.assertEqual(self.numbers(1, 5), [{"_Glow": 2, "_Other": 5}] * 2)
        self.read(start, state("Idle", plays("Idle")), state("Breakout", plays("Breakout")))
        self.assertEqual(self.numbers(1, 5), [{"_Glow": 0, "_Other": 0}] * 2)

    def test_a_texture_can_move(self):
        given = {"gameObject": ("thing", 7), "namedTexture": ("string", fixed("_MainTex"))}
        given |= {"offsetX": ("float", fixed(0.25)), "offsetY": ("float", fixed(0.5))}
        self.read(state("Idle", plays("Idle"), ("SetTextureOffset", given)))
        self.assertEqual(self.numbers(2), [{"_MainTex_ST": {2: 0.25, 3: 0.5}}])

    def test_of_two_states_with_the_same_part_the_one_that_does_more_counts(self):
        more = state("Idle 2", plays("Idle"), sets("_Glow", fixed(1)), sets("_Glow", fixed(2), piece=1))
        self.read(
            state("Idle", plays("Idle"), sets("_Glow", fixed(9))), more, state("Off", ("SetMaterialFloat off", {}))
        )
        self.assertEqual((self.numbers(1), self.numbers(1, piece=1)), ([{"_Glow": 1}], [{"_Glow": 2}]))

    def test_it_can_start_animations(self):
        nods, waves = animation([]), animation([], ends=1.5)
        waves.repeats = False
        found = {(3, "Nods"): nods, (3, "Waves"): waves}
        states = state("Idle", plays("Idle"), starts("Nods")), state("Breakout", plays("Breakout"), starts("Waves"))
        self.read(*states, animations=found)
        self.assertEqual([self.line.animation(3, time) for time in (1, 3)], [(nods, 1), (nods, 1)])
        # That one is over before its state is.
        playing = [self.line.animation(3, time) for time in (5, 6)]
        self.assertEqual([(which, round(time, 3)) for which, time in playing], [(waves, 0.8), (waves, 1.5)])

    def test_an_animation_goes_on_until_the_next_one_starts(self):
        waves = animation([], ends=5.0)
        breakout = state("Breakout", plays("Breakout"), starts("Waves"))
        self.read(state("Idle", plays("Idle")), breakout, animations={(3, "Waves"): waves})
        # It takes 1.9 seconds until everything begins again.
        self.assertEqual([round(self.line.animation(3, time)[1], 3) for time in (4.2, 6, 0, 1)], [0, 1.8, 1.9, 2.9])
        self.assertIn(3, self.line.placed)
        # An animator can also be told to do nothing.
        self.read(state("Idle", plays("Idle"), starts("Empty")), breakout, animations={(3, "Waves"): waves})
        self.assertEqual([bool(self.line.animation(3, time)) for time in (1, 5)], [False, True])

    def test_a_machine_can_leave_the_recording_alone(self):
        appears = animation([], ends=4.0)
        appears.repeats = False
        idle = state("Idle", waits(3.0), to=["Pick"])
        pick = state("Pick", sets("_Glow", fixed(1)), to=["Idle", "Fidget"])
        fidget = state("Fidget", starts("Appears", "AnimatorPlaythroughAction"), sets("_Other", fixed(2)), to=["Pick"])
        self.read(idle, fidget, pick, state("Never", waits(9.0)), animations={(3, "Appears"): appears})
        # The recording takes 6.1 seconds, and this 7.
        self.assertEqual((self.line.length, self.line.idle), (12.2, None))
        self.assertEqual([self.line.animation(3, time)[1] for time in (3, 5, 11)], [0, 2, 4])
        self.assertEqual(self.numbers(1, 5, 11), [{"_Glow": 1, "_Other": 2}] * 3)

    def test_some_machines_only_change_numbers(self):
        glows = sets("_Glow", fixed(1))
        for recordings in ((), ((1, RECORDING),)):
            self.read(state("Idle", glows), recordings=recordings)
            self.assertEqual((self.numbers(1, 99), self.line.idle, self.line.length), ([{"_Glow": 1}] * 2, None, 0))
        self.read(state("Idle", plays("Idle"), glows), recordings=())
        self.assertEqual((self.numbers(1), self.line.idle, self.line.length), ([{}], None, 0))


if __name__ == "__main__":
    unittest.main()
