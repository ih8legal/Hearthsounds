import struct
import types
import unittest

import diamond_models as d
import model_motion as m
from card_frames import NOWHERE
from game_parts import Lists
from test_game_frames import CORNERS, NONE, Things, channels, link, mesh, placed, some_parts, thing
from test_model_machine import RECORDING, fixed, plays, sets, starts, state
from test_model_motion import animation, animation_fields, clip, key, part

ANIMATED = {"m_Enabled": 1, "m_Controller": NONE}


def scene(things):
    """A model's prefab whose root is the thing with the number 1. A transform has the number after its thing's."""
    parts = some_parts({"one": Things(things)})
    return d.Scene(parts, ("one", 1))


def moved(matrix):
    return [round(n, 4) for n in matrix[3::4]]


class Scenes(unittest.TestCase):
    def setUp(self):
        self.scene = scene(
            {
                1: thing("root", 2),
                2: placed(1, 4, position=(9, 9, 9)),
                3: thing("arm", 4),
                4: placed(3, 6, position=(1, 0, 0)),
                5: thing("hand", 6),
                6: placed(5, position=(0, 2, 0)),
            }
        )

    def animate(self, found, node=1):
        self.scene.timeline.add("AnimationTrack", "a", node, [(clip(0, 9), {}, found)])

    def test_the_place_of_the_root_does_not_count(self):
        self.assertEqual(self.scene.at(0, 0), NOWHERE)
        self.assertEqual([moved(self.scene.at(i, 0)) for i in (1, 2)], [[1, 0, 0], [1, 2, 0]])

    def test_an_animation_moves_what_is_below_it(self):
        self.animate(animation([part(m.crc("hand"), m.TRANSFORM, m.PLACE)], still=[0, 5, 0]))
        self.assertEqual([moved(self.scene.at(i, 3)) for i in (1, 2)], [[1, 0, 0], [1, 5, 0]])

    def test_a_turn_can_be_in_degrees(self):
        self.animate(animation([part(m.crc("hand"), m.TRANSFORM, m.DEGREES)], still=[0, 0, 90]))
        self.assertEqual([round(n, 4) for n in self.scene.at(2, 3)[:3]], [0, -1, 0])

    def test_a_timeline_begins_where_a_thing_is(self):
        rising = {"m_CurveCount": 3, "m_SampleRate": 1, "m_BeginTime": 0, "m_SampleArray": [7, 0, 0, 7, 4, 0]}
        self.animate(animation([part(0, m.TRANSFORM, m.PLACE)], sampled=rising))
        self.assertEqual([moved(self.scene.at(1, time)) for time in (0, 0.5)], [[0, 0, 0], [0, 2, 0]])

    def test_an_animation_on_its_own_starts_again(self):
        there = {"m_CurveCount": 3, "m_SampleRate": 1, "m_BeginTime": 0, "m_SampleArray": [0, 0, 0, 0, 1, 0, 0, 2, 0]}
        self.scene.free[1] = animation([part(m.crc("hand"), m.TRANSFORM, m.PLACE)], sampled=there)
        self.assertEqual([moved(self.scene.at(2, time))[1] for time in (0, 1.5, 3.5)], [0, 1.5, 1.5])
        self.assertEqual([self.scene.every(i) for i in (0, 1, 2)], [None, 2, 2])

    def test_when_something_is_there(self):
        self.assertIsNone(d.windows(lambda time: self.scene.shows(2, time), 9))
        self.scene.timeline.add("ActivationTrack", "a", 1, [(clip(2, 3), {}, None), (clip(8, 1), {}, None)])
        self.assertEqual(d.windows(lambda time: self.scene.shows(2, time), 9), [[2, 5], [8, 9]])
        self.scene.nodes[0].active = False
        self.assertEqual(d.windows(lambda time: self.scene.shows(2, time), 9), [])

    def test_the_numbers_of_a_material(self):
        kept = animation([part(m.crc("hand"), 23, m.crc("_Glow") & 0x0FFFFFFF)], still=[3])
        self.animate(kept)
        material = {"names": {"_Glow": False, "_Color": True}}
        self.assertEqual(
            (self.scene.material(2, 0, material, 1), self.scene.material(1, 0, material, 1)), ({"_Glow": 3}, {})
        )


class Lines(unittest.TestCase):
    def test_a_timeline_is_read_from_its_tracks(self):
        value = {"type": 1, "value": 0, "curve": {"m_Curve": [key(0, 0, after=1), key(1, 1, before=1)]}}
        change = {"key": "_Intensity", "entryType": 1, "floatValue": value}
        template = {"m_materialIndex": 0, "m_modifiers": {"m_array": [change]}}
        clips = [{"m_Start": 1, "m_Duration": 2, "m_TimeScale": 1, "m_ClipIn": 0, "m_Asset": link(30)}]
        director = {"m_Enabled": 1, "m_PlayableAsset": link(20)}
        director |= {"m_SceneBindings": [{"key": link(21), "value": link(5)}, {"key": link(22), "value": link(5)}]}
        track = {"m_Name": "Glow", "m_Script": link(40), "m_Clips": clips, "m_Muted": 0}
        things = {
            1: thing("root", 2, 3, 5),
            2: placed(1),
            3: ("PlayableDirector", director),
            5: ("MeshRenderer", {"m_Enabled": 1, "m_SortingOrder": 0, "m_Materials": []}),
            20: ("MonoBehaviour", {"m_Tracks": [link(21), link(22)]}),
            21: ("MonoBehaviour", track),
            22: ("MonoBehaviour", track | {"m_Muted": 1}),
            30: ("MonoBehaviour", {"template": template}),
            40: ("MonoScript", {"m_ClassName": "MaterialModifierTrack"}),
        }
        line = scene(things).timeline
        self.assertEqual((line.numbers(0, 0, 2), line.length), ({"_Intensity": 0.5}, 3))
        self.assertEqual(len(line.modifiers[0]), 1)

    def test_a_scene_that_is_switched_off_has_no_timeline(self):
        director = {"m_Enabled": 1, "m_PlayableAsset": link(20), "m_SceneBindings": []}
        found = scene({1: thing("root", 2, 3, active=0), 2: placed(1), 3: ("PlayableDirector", director)})
        self.assertEqual(found.timeline.length, 0)


class Machines(unittest.TestCase):
    def test_a_machine_is_read_from_its_script(self):
        """It is on the root, plays the recording of the figure, and tells the figure's animator what to do."""

        def on(place, action):
            name, given = action
            meant = {"ownerOption": int(place != 1), "gameObject": {"useVariable": 0, "name": "", "value": link(place)}}
            return name, given | {next(iter(given)): ("thing", meant)}

        def clip_of(name, *clips):
            nodes = {"m_NodeArray": [{"data": {"m_ClipID": which}} for which in clips]}
            return {"data": {"m_NameID": m.crc(name), "m_BlendTreeConstantArray": [{"data": nodes}]}}

        states = [
            state("Idle", on(4, plays("Idle")), on(4, starts("Empty")), on(1, sets("_Glow", fixed(1)))),
            state("Breakout", on(4, plays("Breakout")), on(4, starts("Jump")), on(99, sets("_Glow", fixed(2)))),
        ]
        inside = {"m_DefaultState": 0, "m_StateConstantArray": [clip_of("Empty"), clip_of("Jump", 0)]}
        controller = {"m_AnimationClips": [link(21)], "m_Controller": {"m_StateMachineArray": [{"data": inside}]}}
        machine = {"states": states, "startState": "Idle", "variables": {"floatVariables": []}}
        found = scene(
            {
                1: thing("root", 2, 3),
                2: placed(1, 5),
                3: ("MonoBehaviour", {"m_Enabled": 1, "fsm": machine}),
                4: thing("figure", 5, 6, 7),
                5: placed(4, position=(0, 1, 0)),
                6: ("MonoBehaviour", RECORDING | {"AnimationTexture": NONE}),
                7: ("Animator", {"m_Enabled": 1, "m_Controller": link(20)}),
                20: ("AnimatorController", controller),
                21: ("AnimationClip", animation_fields([part(0, m.TRANSFORM, m.PLACE)], still=[0, 7, 0])),
            }
        )
        self.assertEqual([moved(found.at(1, time)) for time in (1, 5)], [[0, 1, 0], [0, 7, 0]])
        self.assertEqual([found.timeline.numbers(0, 0, time) for time in (1, 5)], [{"_Glow": 1}] * 2)
        self.assertEqual(found.timeline.idle, [0, 4.2])


class Paints(unittest.TestCase):
    def test_numbers_that_change_become_moments(self):
        made = [{"main": {"texture": 1, "part": [1, 1, x, 0]}, "color": [1, 1, 1, 1], "solid": True} for x in (0, 1, 2)]
        found = d.moving(made, [0, 1, 2])
        self.assertEqual(found["main"], {"texture": 1, "part": [[0, 1, 1, 0, 0], [2, 1, 1, 2, 0]]})
        self.assertEqual((found["color"], found["solid"]), ([1, 1, 1, 1], True))

    def test_what_does_nothing_is_left_out(self):
        main = {"texture": 1, "roll": [0, 0], "second": False, "kind": 0}
        glow = {"texture": 2, "color": [[0, 0, 0, 0], [1, 0, 0, 0]], "turn": [0, 0]}
        made = {"main": main, "glow": glow, "push": {"texture": 3, "by": [0]}, "light": [0], "solid": True}
        self.assertEqual(d.tidy(made), {"main": {"texture": 1}, "solid": True})
        effect = {"texture": 4, "how": [0, 0, 0, 0], "push": [0.1, 0], "roll": [0, 1]}
        self.assertEqual(d.tidy({"main": main, "effect": effect})["effect"], effect)

    def test_a_shader_can_ask_the_material_for_its_state(self):
        material = {"floats": {"_SrcBlend": 5.0}, "defaults": {"_DstBlend": 10.0}}
        states = [{"name": name, "val": 1.0} for name in ("_SrcBlend", "_DstBlend", "_Other", "<noninit>", "")]
        self.assertEqual([d.setting(material, state) for state in states], [5, 10, 1, 1, 1])

    def test_turns(self):
        for degrees, (x, y, z, w) in {
            (90, 0, 0): (1, 0, 0, 1),
            (0, 0, 90): (0, 0, 1, 1),
            (0, 180, 0): (0, 2, 0, 0),
        }.items():
            half = 0.5**0.5 if w else 0.5
            expected = [n * half for n in (x, y, z, w)]
            self.assertEqual([round(n, 5) for n in d.turned(degrees)], [round(n, 5) for n in expected])
        back = d.multiplied(d.conjugate(d.turned((10, 20, 30))), d.turned((10, 20, 30)))
        self.assertEqual([round(abs(n), 5) for n in back], [0, 0, 0, 1])


class Models(unittest.TestCase):
    """What is in and behind the opening of a card's frame. Few cards have meshes of their own for that, and not all have
    a texture for what is behind the scene."""

    NUMBERS = {"plane": "in.fbx:" + "a" * 32, "wall": "behind.fbx:" + "a" * 32, "backdrop": "sky.png:" + "c" * 32}
    BLACK = dict.fromkeys("rgba", 0.0)

    def model(self, own, share=1, corners=(0, 1, 2)):
        """The mesh is a square whose corners go around, and whose upper right one is the third. `share` is how much of
        the picture's width it shows."""
        square = [(0, 0), (0, 1), (1, 1), (1, 0)]
        points = b"".join(struct.pack("<5f", right * 2, 9, up * 2, right * share, up) for right, up in square)
        used = channels((0, (0, 0, 3)), (4, (12, 0, 2)))
        data = {"m_VertexCount": 4, "m_DataSize": list(points), "m_Channels": used}
        triangles = list(struct.pack(f"<{len(corners)}H", *corners))
        things = {1: thing("root", 2), 2: placed(1), 3: thing("plane", 4, 5), 4: placed(3)}
        things |= {
            5: ("MeshFilter", {"m_Mesh": link(6)}),
            6: ("Mesh", mesh(m_VertexData=data, m_IndexBuffer=triangles)),
        }
        models = d.Models(some_parts({"one": Things(things)}), "6000")
        models.parts.numbered = lambda number, kind: ("one", {"a": 3, "c": 7}[number[0]])
        models.lists = types.SimpleNamespace(
            meshes=[{"at": [0, 4, 20], "uv": [12, 4, 20]}] * 7,
            model=lambda mesh, fields: fields["uv"],
            texture=lambda texture: texture,
        )
        return models.model(("one", 1), {"clear": self.BLACK} | own)

    def test_a_card_can_bring_its_own(self):
        found = self.model(self.NUMBERS | {"clear": {"r": 1.0, "g": 0.0, "b": 0.0118, "a": 1.0}})
        self.assertEqual([found[name] for name in (*self.NUMBERS, "clear")], [4, 6, ("one", 7), [1, 0, 0.012]])

    def test_most_cards_do_not(self):
        self.assertFalse({*self.NUMBERS, "clear"} & self.model(dict.fromkeys(self.NUMBERS, "")).keys())

    def test_a_mesh_that_stretches_the_picture_is_left_out(self):
        self.assertEqual(["plane" in self.model(self.NUMBERS, share) for share in (0.92, 0.99)], [False, True])

    def test_a_mesh_that_shows_the_scene_under_the_name_is_left_out(self):
        for corners in ((0, 1, 2, 2, 3, 0), (0, 3, 2), (0, 2, 3)):
            self.assertNotIn("plane", self.model(self.NUMBERS, corners=corners))
        self.assertIn("plane", self.model(self.NUMBERS, corners=(0, 1, 2, 0, 3, 3)))


class Meshes(unittest.TestCase):
    COUNT = 3

    def tree(self, numbered=(6,), **more):
        """A mesh with places, and in a second stream three places on textures. The ones in `numbered` say which point of
        a recording it is."""
        first = b"".join(struct.pack("<3f", i, 0, 0) for i in range(self.COUNT)).ljust(48, b"-")
        middle = d.MIDDLE
        rows = [
            [((i + 0.5) / self.COUNT, middle if c in numbered else 0.9) for c in (4, 5, 6)] for i in range(self.COUNT)
        ]
        points = first + b"".join(struct.pack("<6f", *(n for pair in row for n in pair)) for row in rows)
        channels = [{"stream": 0, "offset": 0, "format": 0, "dimension": 0} for _ in range(8)]
        channels[0] = channels[0] | {"dimension": 3}
        for i, c in enumerate((4, 5, 6)):
            channels[c] = {"stream": 1, "offset": 8 * i, "format": 0, "dimension": 2}
        data = {"m_VertexCount": self.COUNT, "m_DataSize": list(points), "m_Channels": channels}
        return mesh(m_VertexData=data, **more), points

    def test_streams_come_one_after_the_other(self):
        layout = Lists.layout(self.tree()[0])
        self.assertEqual(
            {c: (*found,) for c, found in layout.items()},
            {0: (0, 0, 12, 36), 4: (48, 0, 24, 120), 5: (56, 0, 24, 120), 6: (64, 0, 24, 120)},
        )

    def test_a_mesh_ends_where_its_last_point_does(self):
        # Five places of 12 bytes, and from byte 64 on five colors, each with a place on a texture.
        used = {0: (0, 0, 0, 3), 3: (1, 0, 2, 4), 4: (1, 4, 0, 2)}
        names = ("stream", "offset", "format", "dimension")
        channels = [dict(zip(names, used.get(i, (0, 0, 0, 0)))) for i in range(8)]
        tree = {
            "m_Name": "a mesh",
            "m_MeshCompression": 0,
            "m_VertexData": {"m_VertexCount": 5, "m_Channels": channels},
        }
        layout = Lists.layout(tree)
        self.assertEqual(
            [(c.start, c.each, c.ends) for c in layout.values()], [(0, 12, 60), (64, 12, 124), (68, 12, 124)]
        )

    def test_what_the_app_could_not_read_is_refused(self):
        models = d.Models(None, "6000")
        models.lists = types.SimpleNamespace(meshes=[], textures=[[0, 64, 9]], model=lambda mesh, _: mesh)
        made = {"points": 100, "frames": 2, "rate": 1.000001, "span": 2}
        self.assertEqual(models._recording(made, 0), {"points": 100, "frames": 2, "rate": 1.0, "span": 2, "texture": 0})
        with self.assertRaises(ValueError):
            models._recording(made | {"frames": 3}, 0)
        models.lists.meshes = [{"at": [0, 4, 24], "uv": [12, 4, 24]}, {"at": [0, 4, 12], "uv": [48, 4, 24]}]
        self.assertEqual(models._for_frame(0, d.POINTS), 0)
        with self.assertRaises(ValueError):
            models._for_frame(1, d.POINTS)

    def test_where_the_numbers_of_the_points_are(self):
        self.assertEqual([d.point_numbers(*self.tree(numbered)) for numbered in ((6,), (5,), (5, 6))], [6, 5, 5])

    def test_the_row_of_a_mesh(self):
        tree, points = self.tree()
        raw = b"mesh" + struct.pack("<I", len(CORNERS)) + CORNERS + struct.pack("<I", len(points)) + points
        lists = Lists(some_parts({"one": Things({7: ("Mesh", tree)}, raw={7: (raw, 0)})}), "6000")
        found = []
        lists._parts.bytes_at = lambda _, wanted: raw.index(wanted)
        lists._listing.piece = lambda name, at, size: found.append((name, at, size)) or (len(found) - 1, 5)
        fields = {"at": 0, "uv": 4, "uv2": 5, "number": 5}
        self.assertEqual([lists.model(("one", 7), fields) for _ in range(2)], [0, 0])
        self.assertEqual(lists.meshes[0]["points"], [0, 5, 48 + 72, 3])
        rows = {name: lists.meshes[0][name] for name in fields}
        self.assertEqual(rows, {"at": [0, 4, 12], "uv": [48, 4, 24], "uv2": [56, 4, 24], "number": [56, 4, 24]})
        self.assertEqual(found[0], ("one", raw.index(points), 48 + 72))


if __name__ == "__main__":
    unittest.main()
