import struct
import unittest
from unittest import mock

import game_art as g
import sound_places as s
from test_sound_places import CONTENTS, bundle, container, lz4


class StoredFile:
    """A game with one file, which counts what was asked for."""

    def __init__(self, stored):
        self.stored, self.asked = stored, []

    def start(self, _, size):
        self.asked.append(size)
        return self.stored[:size]


class Starts(unittest.TestCase):
    NAMES = {"CAB-1": (0, 90_000), "CAB-1.resS": (90_000, 110_000)}

    def read(self, stored, head):
        game = StoredFile(stored)
        with mock.patch.object(g, "HEAD", head):
            return g.read_start(game, ("Data/Win/a.unity3d", "", 0)), game.asked

    def test_what_is_in_a_file_comes_from_its_start(self):
        stored = container(bundle(CONTENTS, self.NAMES))
        start, asked = self.read(stored, 150_000)
        self.assertEqual([start.name, start.inside, asked], ["CAB-1", CONTENTS[:90_000], [150_000]])
        self.assertEqual(start.files["CAB-1.resS"], 90_000)
        self.assertEqual(start.first, s.pieces_start(stored))

    def test_it_asks_for_more_if_the_list_of_contents_is_long(self):
        stored = container(bundle(CONTENTS, self.NAMES))
        start, asked = self.read(stored, 70_000)
        self.assertEqual(start.inside, CONTENTS[:90_000])
        self.assertEqual(len(asked), 2)
        self.assertLess(asked[1], 110_000)

    @unittest.skipUnless(lz4, "needs lz4")
    def test_a_packed_list_of_contents(self):
        start, _ = self.read(container(bundle(CONTENTS, self.NAMES, packed=range(0, 200, 3))), 150_000)
        self.assertEqual(start.inside, CONTENTS[:90_000])

    def test_a_file_that_is_stored_in_another_way_is_left_out(self):
        self.assertIsNone(self.read(container(bundle(CONTENTS, self.NAMES), piece=30_000), 150_000)[0])


class Textures(unittest.TestCase):
    def read(self, texture, asked=5, raw=None):
        """Reads a texture that starts 100 bytes into the file with pictures, which is 1,000 bytes into the bundle."""
        stream = {"path": "archive:/CAB-1/CAB-1.resS", "offset": 100, "size": 4_000}
        tree = {"m_Width": 64, "m_Height": 32, "m_TextureFormat": 10, "m_StreamData": stream, "m_MipCount": 7}
        tree |= {"m_TextureSettings": {"m_WrapU": 1, "m_WrapV": 0}} | texture
        things = mock.Mock(
            inside={"n" * 32: 5},
            tree=lambda _: tree,
            kind=lambda place: "Texture2D" if place == 5 else None,
            raw=lambda _: raw,
        )
        start = g.Start(
            None, 0, [s.Block(300, 9_000, 0, 9_000, s.PLAIN)], {"CAB-1": 0, "CAB-1.resS": 1_000}, "CAB-1", b""
        )
        with mock.patch.object(g, "UnityFile", return_value=things):
            return g.textures_in((start, [asked], "6000"))

    def test_only_the_largest_size_of_a_texture_is_listed(self):
        place = [1_400, 64 // 4 * 32 // 4 * 8]
        for asked in (5, "n" * 32):
            self.assertEqual(self.read({}, asked), ({asked: [64, 32, 10, 1, 0, *place]}, {}))
        for kind, size in {12: 2_048, 3: 6_144, 4: 8_192}.items():
            stream = {"path": "CAB-1.resS", "offset": 0, "size": 9_000}
            found, _ = self.read({"m_TextureFormat": kind, "m_StreamData": stream})
            self.assertEqual(found[5], [64, 32, kind, 1, 0, 1_300, size])

    def test_a_small_texture_can_be_right_in_its_thing(self):
        pixels = bytes(range(64)) * 16
        inline = {"m_StreamData": {"path": "", "offset": 0, "size": 0}, "image data": pixels}
        raw = b"fields" + struct.pack("<I", 1_024) + pixels  # 50 bytes into a file that is 300 bytes into the bundle
        found, odd = self.read(inline, raw=(raw, 50))
        self.assertEqual((found[5][5:], odd), ([350 + 10, 1_024], {}))

    def test_of_a_huge_texture_a_smaller_copy_is_listed(self):
        with mock.patch.object(g, "LARGEST", 16):  # the copies before it are 64 by 32 and 32 by 16
            self.assertEqual(self.read({})[0][5], [16, 8, 10, 1, 0, 1_400 + 1_024 + 256, 64])

    def test_a_texture_the_app_cannot_use_is_counted(self):
        self.assertEqual(self.read({"m_TextureFormat": 25}), ({}, {"format 25": 1}))
        nowhere = {"path": "CAB-9.resS", "offset": 0, "size": 9_000}
        self.assertEqual(self.read({"m_StreamData": nowhere}), ({}, {"in an unknown file": 1}))
        self.assertEqual(self.read({"m_Width": 512}), ({}, {"packed in an unknown way": 1}))
        self.assertEqual(self.read({}, asked=6), ({}, {}))


if __name__ == "__main__":
    unittest.main()
