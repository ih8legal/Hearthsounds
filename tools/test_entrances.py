import collections
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import entrances as e
from card_frames import NOWHERE, matrix
from spell_effects import Heard
from test_particles import const, fields


class Spans(unittest.TestCase):
    def test_what_is_there_at_the_end_stays(self):
        self.assertEqual(e.to_the_end([[0, 1], [2, 5]], 5), [[0, 1], [2, 6]])
        self.assertEqual((e.to_the_end(None, 5), e.to_the_end([], 5)), (None, []))


class Blending(unittest.TestCase):
    def blend(self, *blend):
        made = {"blend": [*blend, *blend], "paint": {}}
        e.on_board(made)
        return made["blend"], made["paint"]

    def test_the_board_can_be_seen_through_what_is_painted(self):
        self.assertEqual(self.blend(5, 10), ([5, 10, 1, 10], {}))
        self.assertEqual(self.blend(5, 1), ([5, 1, 0, 1], {}))  # Light hides nothing.
        self.assertEqual(self.blend(1, 6), ([1, 6, 1, 10], {"shines": True}))  # Only bright light does.
        self.assertEqual(self.blend(2, 0), ([2, 0, 1, 10], {"shades": True}))
        solid = {"paint": {"solid": True}}
        e.on_board(solid)
        self.assertEqual(solid, {"paint": {"solid": True}})


class Sounds(unittest.TestCase):
    def test_the_same_clip_at_the_same_time_is_heard_once(self):
        heard = [Heard(1.5, ["roar", "growl"], 0.5), Heard(0, ["crash"], 1), Heard(1.5, ["roar"], 0.8, ends=2)]
        heard += [Heard(3, ["hum"], 1, ends=4.25), Heard(5, ["never"], 1, ends=5)]
        found = e.heard(types.SimpleNamespace(heard=heard))
        self.assertEqual(found, [["crash", 0, 1], ["roar", 1.5, 0.8], ["hum", 3, 1, 1.25]])


class Places(unittest.TestCase):
    def test_another_size_at_the_same_place(self):
        at = matrix([1, 2, 3], [0, 0, 0, 1], [2, 2, 2])
        self.assertEqual(e.with_scale(at, [1, 3, 5]), matrix([1, 2, 3], [0, 0, 0, 1], [1, 3, 5]))


class Files(unittest.TestCase):
    """An entrance with a square that comes down, and with sparks."""

    def made(self, *nodes, lands=1, **more):
        parts = mock.Mock()
        makes = e.Entrances(parts, "6000")
        makes.materials = collections.defaultdict(
            lambda: {"shader": "Hero/Particle/Particle Additive", "queue": 3000, "blend": [], "cull": 0, "writes": 0}
        )
        usual = {
            "drawn": True,
            "bones": [],
            "order": 0,
            "system": None,
            "mesh": None,
            "fudge": 0,
            "at": [0, 0, [1] * 3],
        }
        usual |= {"materials": ["paint"], "face": None, "recording": None}
        show = types.SimpleNamespace(
            nodes=[types.SimpleNamespace(**usual | node) for node in nodes],
            films=[],
            visible={},
            lands=lands,
            odd={},
            shakes=[],
            stage=types.SimpleNamespace(unknown={}, heard=[], voice=0),
            actor=types.SimpleNamespace(shows=lambda time: time >= 0.5),
            shows=lambda i, time: True,
            matrix=lambda thing, time: NOWHERE,
            at=lambda i, time: matrix([i, max(1 - time, 0), 0], [0, 0, 0, 1], [1] * 3),
            moves=lambda i: True,
            changes=lambda i: False,
            seen=lambda i, length: None,
            shade=lambda time: [1, 1, 1],
            by_place=lambda place: place,
            runs=lambda i: [(0.25, 0.5, 2.0)],
        )
        vars(show).update(more)
        paint = {"main": {"texture": 0, "part": [1, 1, 0, 0]}}
        thing = lambda show, i, *_: {"mesh": show.nodes[i].mesh, "paint": dict(paint), "blend": [5, 1, 5, 1]}  # noqa: E731
        with mock.patch.object(e, "Show", return_value=show), mock.patch.object(makes, "_thing", thing):
            return makes.entrance("thing")

    FACE = {"m_RenderMode": 0, "m_RenderAlignment": 0, "m_MaxParticleSize": 0.5}
    FACE |= {name: dict.fromkeys("xyz", 0) for name in ("m_Pivot", "m_Flip")}

    def test_where_the_minion_and_the_things_are(self):
        made, sounds, voice = self.made({"mesh": -1})
        self.assertEqual((made["lands"], made["length"], sounds, voice), (1, 4, [], 0))
        self.assertEqual(made["card"]["at"], NOWHERE)
        [[begins, ends]] = made["card"]["when"]
        self.assertTrue(0.45 < begins < 0.55 and ends > made["length"])
        [thing] = made["things"]
        self.assertEqual((thing["mesh"], thing["blend"]), (-1, [5, 1, 0, 1]))
        self.assertEqual([[row[0], row[8]] for row in thing["at"]][0], [0, 1])
        self.assertAlmostEqual(next(row[0] for row in thing["at"] if row[8] == 0), 1, delta=0.05)
        self.assertFalse({"shake", "shade"} & made.keys())

    def test_particles_have_a_system_and_no_mesh(self):
        made, *_ = self.made({"system": fields(), "face": self.FACE})
        [thing] = made["things"]
        self.assertEqual((thing["plays"], thing["system"]["lasts"], "mesh" in thing), ([0.25, 0.5, 2], 5, False))
        self.assertTrue(thing["paint"]["points"])
        self.assertEqual(made["length"], 2)

    def test_some_begin_at_others_and_the_order_can_change(self):
        sub = {"emitter": {"m_FileID": 0, "m_PathID": 1}, "type": 2, "properties": 0, "emitProbability": 1}
        first = fields(SubModule={"enabled": 1, "subEmitters": [sub]})
        nodes = {"system": first, "face": self.FACE, "order": 5}, {"system": fields(), "face": self.FACE}
        made, *_ = self.made(*nodes)
        self.assertEqual([thing.get("subs") for thing in made["things"]], [None, [{"system": 0, "dies": True}]])
        self.assertEqual([thing.get("plays") for thing in made["things"]], [None, [0.25, 0.5, 2]])

    def test_ribbons_are_things_of_their_own(self):
        trail = {"enabled": 1, "mode": 0, "ratio": 1, "lifetime": const(0.5), "minVertexDistance": 0.1}
        trail |= {"textureMode": 0, "dieWithParticles": 0, "sizeAffectsWidth": 1, "inheritParticleColor": 0}
        white = {"minMaxState": 0, "maxColor": dict.fromkeys("rgba", 1), "minColor": dict.fromkeys("rgba", 1)}
        trail |= {"colorOverLifetime": white, "colorOverTrail": white, "widthOverTrail": const(1)}
        node = {"system": fields(TrailModule=trail), "face": self.FACE, "materials": ["paint", "ribbon"]}
        made, *_ = self.made(node)
        ribbon, sparks = made["things"]
        self.assertEqual((ribbon["follows"], sparks["system"]["trail"]["bySize"]), (1, True))
        hidden, *_ = self.made(node | {"face": self.FACE | {"m_RenderMode": e.ONLY_TRAILS}})
        self.assertEqual([thing.get("when") for thing in hidden["things"]], [None, []])

    def test_some_cannot_be_shown(self):
        square = {"mesh": 10210}
        for nodes, more in (([], {}), ([square], {"films": [0]})):
            with self.assertRaises(e.LeftOut):
                self.made(*nodes, **more)
        self.made(square, films=[0], shows=lambda i, time: False)  # This one is never on.

    def test_the_camera_and_the_board(self):
        shakes = [(0.5, 1, 0.4, lambda share: 1 - share)]
        made, *_ = self.made({"mesh": -1}, shakes=shakes, shade=lambda time: [0.5, 0.5, 1] if time > 1 else [1, 1, 1])
        self.assertAlmostEqual(max(much for _, much in made["shake"]), 0.4, places=1)
        self.assertEqual((made["shade"][0], made["shade"][-1][1:]), ([0, 1, 1, 1], [0.5, 0.5, 1]))


class Works(unittest.TestCase):
    def work(self, entrance):
        makes = types.SimpleNamespace(odd=collections.Counter(old=1), unknown={"old"}, entrance=entrance)
        makes.parts = mock.Mock(numbered=lambda number, kind: ("file", 1) if number != "gone" else None)
        with tempfile.TemporaryDirectory() as folder:
            found = [e.Work(makes, ["https://a/"], Path(folder))(number) for number in ("one", "gone")]
            return found, {file.stem: file.read_text() for file in Path(folder).iterdir()}

    def test_each_entrance_gets_a_file(self):
        found, files = self.work(lambda thing: ({"length": 1}, [["roar", 0, 1]], 0.5))
        [name] = files
        self.assertEqual(files[name], '{"servers":["https://a/"],"length":1}')
        self.assertEqual(found[0], ("one", name, [["roar", 0, 1]], 0.5, {}, set()))
        self.assertEqual((found[1][1], found[1][4]), (None, {"left out: not in the game any more": 1}))

    def test_an_entrance_can_be_left_out(self):
        found, files = self.work(mock.Mock(side_effect=e.LeftOut("too much")))
        self.assertEqual((files, found[0][1:5]), ({}, (None, [], 0, {"left out: too much": 1})))

    def test_one_that_cannot_be_read_does_not_stop_the_others(self):
        with mock.patch.object(e.traceback, "print_exc"):
            found, files = self.work(mock.Mock(side_effect=ValueError("strange")))
        self.assertEqual((files, found[0][1:4]), ({}, (None, [], 0)))
        self.assertEqual(found[0][4], {"left out: ValueError('strange')": 1})


if __name__ == "__main__":
    unittest.main()
