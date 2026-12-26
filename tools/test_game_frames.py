import contextlib
import io
import struct
import unittest

import game_art
import game_frames as g
import sound_places as s
from game_parts import Listing, Parts
from test_game_art import StoredFile
from test_sound_places import bundle, container
from unity_file import UnityFile

NONE = {"m_FileID": 0, "m_PathID": 0}


def link(place, file=0):
    return {"m_FileID": file, "m_PathID": place}


class Things:
    """Stands in for UnityFile. `things` is {place: (kind, fields)}."""

    _components, parts, children = UnityFile._components, UnityFile.parts, UnityFile.children

    def __init__(self, things, outside=(), raw=(), inside=()):
        self.things, self.outside, self._raw, self.inside = things, list(outside), dict(raw), dict(inside)
        self.together = {number: [place] for number, place in self.inside.items()}

    def tree(self, place):
        return self.things[place][1]

    def kind(self, place):
        return self.things[place][0] if place in self.things else None

    def owner(self, place):
        return self.tree(place)["m_GameObject"]["m_PathID"]

    def raw(self, place):
        return self._raw[place]


def some_parts(files, starts=(), inner=(), game=None):
    """The game's things without the game."""
    parts = Parts.__new__(Parts)
    parts.game, parts._reader = game, None
    parts._files, parts._starts, parts._inner = dict(files), dict(starts), dict(inner)
    parts._needs, parts._names, parts.where = {}, [], {}
    return parts


CORNERS = struct.pack("<6H", 0, 1, 2, 2, 1, 3)
POINTS = b"".join(struct.pack("<3f4b2e", *p) for p in [(0, 0, 0, 1, 2, 3, 4, 0, 0), (1, 0, 2, 1, 2, 3, 4, 1, 0.5)] * 2)


def channels(*used):
    """`used` is {number of the channel: (offset, kind, how many)}."""
    given = dict(used)
    rows = [given.get(i, (0, 0, 0)) for i in range(8)]
    return [{"stream": 0, "offset": at, "format": kind, "dimension": many} for at, kind, many in rows]


def mesh(**more):
    data = {"m_VertexCount": 4, "m_DataSize": list(POINTS), "m_Channels": channels((0, (0, 0, 3)), (4, (16, 1, 2)))}
    piece = {"firstByte": 0, "indexCount": 3, "topology": 0, "baseVertex": 0}
    tree = {"m_Name": "a mesh", "m_VertexData": data, "m_MeshCompression": 0, "m_IndexFormat": 0}
    tree |= {"m_StreamData": {"path": "", "offset": 0}, "m_IndexBuffer": list(CORNERS)}
    return tree | {"m_SubMeshes": [piece, piece | {"firstByte": 6}]} | more


class Lists(unittest.TestCase):
    def setUp(self):
        thing = b"head" + struct.pack("<I", 12) + CORNERS + struct.pack("<I", len(POINTS)) + POINTS
        self.contents = bytes(4_321) + thing + bytes(range(256)) * 20
        self.stored = container(bundle(self.contents, {"CAB-1": (0, len(self.contents))}, block=100))
        self.game = StoredFile(self.stored)
        self.game.where = lambda file: ("key", 500, len(self.stored))
        self.start = game_art.read_start(self.game, ("one.unity3d", "", 0))
        self.thing = thing

    def lists(self, tree):
        file = Things({7: ("Mesh", tree)}, raw={7: (self.thing, 4_321)})
        parts = some_parts({"one": file}, {"one": self.start}, game=self.game)
        return g.Lists(parts, "6000")

    def fetched(self, lists, number):
        """What the app gets for a piece."""
        file, *place = lists.pieces[number]
        key, begins = lists.files[file]
        at, size = s.span(place)
        self.assertEqual(key, "key")
        begins += at - 500  # 500 is where the file starts in what the server has
        return s.take(self.stored[begins : begins + size], place)

    def test_a_mesh_is_where_the_list_says(self):
        lists = self.lists(mesh())
        self.assertEqual([lists.mesh(("one", 7)), lists.mesh(("one", 7)), lists.mesh("quad")], [0, 0, -1])
        (row,) = lists.meshes
        piece, at, count, each = row["points"]
        self.assertEqual((count, each, row["uv"]), (4, 20, [16, 2]))
        self.assertEqual(self.fetched(lists, piece)[at : at + 80], POINTS)
        piece, at, size = row["corners"]
        self.assertEqual((self.fetched(lists, piece)[at : at + 12], size), (CORNERS, 2))
        self.assertEqual((row["pieces"], "uv2" in row), ([[0, 3], [3, 3]], False))

    def test_a_mesh_can_have_several_places_on_its_texture(self):
        data = mesh()["m_VertexData"] | {"m_Channels": channels((0, (0, 0, 3)), (4, (16, 1, 2)), (6, (12, 1, 2)))}
        lists = self.lists(mesh(m_VertexData=data))
        self.assertEqual([lists.mesh(("one", 7)), lists.mesh(("one", 7), 6), lists.mesh(("one", 7), 6)], [0, 1, 1])
        self.assertEqual([row["uv"] for row in lists.meshes], [[16, 2], [12, 2]])

    def test_things_next_to_each_other_share_a_piece(self):
        lists = self.lists(mesh())
        listing = Listing(lists._parts)
        first, second = listing.piece("one", 4_330, 20), listing.piece("one", 4_301, 99)
        self.assertEqual((first, second), ((0, 30), (0, 1)))
        self.assertEqual(listing.piece("one", 4_350, 100), (1, 50))
        self.assertEqual((len(listing.pieces), listing.files), (2, [["key", 500 + self.start.first]]))

    def test_a_mesh_in_an_unknown_form_is_not_taken(self):
        apart = mesh()["m_VertexData"]
        apart = apart | {"m_Channels": [c | {"stream": i // 4} for i, c in enumerate(apart["m_Channels"])]}
        for more in (
            {"m_MeshCompression": 1},
            {"m_SubMeshes": [mesh()["m_SubMeshes"][0] | {"topology": 2}]},
            {"m_VertexData": apart},
        ):
            with self.assertRaises(ValueError):
                self.lists(mesh(**more)).mesh(("one", 7))

    def test_a_font(self):
        tree = {"m_FontData": [b - 256 if b > 127 else b for b in POINTS], "m_FontSize": 20}
        lists = self.lists(tree | {"m_LineSpacing": 24.0, "m_Ascent": 18.0})
        lists.font(("one", 7))
        ((piece, at, size, *form),) = lists.fonts
        self.assertEqual((self.fetched(lists, piece)[at : at + size], form), (POINTS, [1.2, 0.9]))


def placed(owner, *below, position=(0, 0, 0)):
    names = "xyz"
    fields = {"m_LocalPosition": dict(zip(names, position)), "m_LocalScale": dict.fromkeys(names, 1)}
    fields |= {"m_LocalRotation": {"x": 0, "y": 0, "z": 0, "w": 1}, "m_Children": [link(b) for b in below]}
    return "Transform", fields | {"m_GameObject": link(owner)}


def thing(name, *components, active=1):
    return "GameObject", {
        "m_Name": name,
        "m_IsActive": active,
        "m_Component": [{"component": link(c)} for c in components],
    }


class Landings(unittest.TestCase):
    def setUp(self):
        def material(texture):
            slots = {"_SecondTex": link(99, 1), "_MainTex": link(texture, 1)}
            return "Material", {"m_SavedProperties": {"m_TexEnvs": [(n, {"m_Texture": t}) for n, t in slots.items()]}}

        def drawn(kind, material, on):
            return kind, {"m_Enabled": on, "m_Materials": [link(material), NONE]}

        things = {1: thing("landing", 2), 2: placed(1, 5, 8, 11)}
        things |= {4: thing("motes", 5, 6), 5: placed(4), 6: drawn("ParticleSystemRenderer", 20, 0), 20: material(40)}
        things |= {7: thing("dust", 8, 9), 8: placed(7), 9: drawn("ParticleSystemRenderer", 21, 1), 21: material(41)}
        things |= {10: thing("RingCracks", 11, 12), 11: placed(10), 12: drawn("MeshRenderer", 22, 0), 22: material(42)}
        board = {1: thing("STW", 2), 2: placed(1, 5, 8), 4: thing("Frame", 5, 6), 5: placed(4)}
        board |= {6: drawn("MeshRenderer", 20, 1), 7: thing("PlaySurface1", 8, 9), 8: placed(7)}
        board |= {9: drawn("MeshRenderer", 21, 1), 20: material(50), 21: material(51)}
        files = {"landing": Things(things, ["textures"]), "board": Things(board, ["textures"], inside={"a" * 32: 1})}
        self.parts, self.landing = some_parts(files, inner={"textures": "textures"}), things
        self.parts.where = {"a" * 32: "board"}
        self.parts._reader = type("Reader", (), {"names": files})

    def test_the_dust_is_what_the_first_particles_that_show_are_made_of(self):
        self.assertEqual(g.dust_of(self.parts, ("landing", 1)), ("textures", 41))
        self.landing[9][1]["m_Enabled"] = 0
        with self.assertRaises(ValueError):
            g.dust_of(self.parts, ("landing", 1))

    def test_the_cracks_dont_show_at_first(self):
        self.assertEqual(g.cracks_of(self.parts, ("landing", 1)), ("textures", 42))

    def test_a_set_without_a_board_that_can_be_found_gets_none(self):
        rows = [{"m_prefab": "STW.prefab:" + "a" * 32}, {"m_prefab": "ICC.prefab:" + "b" * 32}, {"m_prefab": None}]
        with contextlib.redirect_stdout(io.StringIO()) as said:
            boards = g.boards_of(self.parts, rows, {"ICECROWN": "ICC", "LEGACY": "STW", "TITANS": "TTN"})
        self.assertEqual(boards, {"": ("textures", 51), "LEGACY": ("textures", 51)})
        self.assertEqual(said.getvalue().split("\n")[:2], ["The game has no board ICC", "The game has no board TTN"])


class Trees(unittest.TestCase):
    def setUp(self):
        script = ("MonoBehaviour", {"m_Script": link(30, 1), "m_Prefab": "inner.prefab:" + "a" * 32})
        renderer = {"m_Enabled": 1, "m_Materials": [link(20), NONE]}
        card = {
            1: thing("card", 2, 3, 99),
            2: placed(1, 5, position=(9, 9, 9)),
            3: script,
            4: thing("front", 5, 6, 7),
            5: placed(4, position=(1, 2, 3)),
            6: ("MeshFilter", {"m_Mesh": link(40, 1)}),
            7: ("MeshRenderer", renderer),
            20: ("Material", self.material()),
        }
        inner = {
            1: thing("inner", 2, 3),
            2: placed(1, position=(5, 5, 5)),
            3: ("MeshFilter", {"m_Mesh": link(10210, 1)}),
        }
        others = {
            30: ("MonoScript", {"m_ClassName": "NestedPrefab"}),
            50: ("Shader", {"m_ParsedForm": {"m_Name": "S"}}),
        }
        files = {
            "card": Things(card, ["others"]),
            "inner": Things(inner, ["unity default resources"], inside={"a" * 32: 1}),
            "others": Things(others),
        }
        parts = some_parts(files, inner={"others": "others"})
        parts.where = {"a" * 32: "inner"}
        parts._reader = type("Reader", (), {"names": files})
        self.gatherer = g.Gatherer(parts)

    def material(self):
        slot = {"m_Texture": link(8, 1), "m_Scale": {"x": 5, "y": 4}, "m_Offset": {"x": 0.5, "y": 0}}
        saved = {"m_TexEnvs": [("_MainTex", slot), ("_Bump", slot | {"m_Texture": NONE})]}
        saved |= {"m_Floats": [("_Strength", 2)], "m_Colors": [("_Color", {"r": 1, "g": 0, "b": 0, "a": 1})]}
        return {"m_SavedProperties": saved, "m_Shader": link(50, 1)}

    def test_a_tree_with_another_one_in_it(self):
        tree = self.gatherer.tree(("card", 1), g.NOWHERE)
        self.assertEqual((tree["at"], [node["name"] for node in tree["below"]]), (g.NOWHERE, ["front", "inner"]))
        front, inner = tree["below"]
        self.assertEqual((front["at"][3::4], front["mesh"], front["drawn"]), ([1, 2, 3], ("others", 40), True))
        self.assertEqual((front["ids"], front["materials"]), ({4, 5, 6, 7}, [("card", 20), None]))
        self.assertEqual((inner["at"][3::4], inner["mesh"], inner["file"]), ([0, 0, 0], "quad", "inner"))

    def test_a_material(self):
        self.gatherer.tree(("card", 1))
        found = self.gatherer.materials["card", 20]
        self.assertEqual(
            (found["shader"], found["floats"], found["colors"]), ("S", {"_Strength": 2}, {"_Color": [1, 0, 0, 1]})
        )
        self.assertEqual(found["textures"], {"_MainTex": (("others", 8), [5, 4], [0.5, 0])})


if __name__ == "__main__":
    unittest.main()
