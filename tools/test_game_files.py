import struct
import unittest
import zlib

import game_files as g
import game_sounds


def blte(*blocks):
    table = b"".join(struct.pack(">II16x", len(b), 0) for b in blocks)
    header = b"BLTE" + struct.pack(">I", 12 + len(table)) + b"\x0f" + len(blocks).to_bytes(3, "big")
    return header + table + b"".join(blocks)


class Formats(unittest.TestCase):
    def test_containers_with_several_blocks_or_just_one(self):
        self.assertEqual(g.unpack(blte(b"Nplain ", b"Z" + zlib.compress(b"packed"))), b"plain packed")
        self.assertEqual(g.unpack(b"BLTE" + bytes(4) + b"Nonly"), b"only")
        with self.assertRaises(ValueError):
            g.unpack(blte(b"Eencrypted"))

    def test_the_file_list(self):
        data = b"IN" + struct.pack(">BBHI", 1, 16, 2, 2)
        data += b"Windows\0" + b"\0\1" + b"\xc0" + b"enUS\0" + b"\0\3" + b"\x40"
        data += b"Data/a.unity3d\0" + b"\x11" * 16 + struct.pack(">I", 5)
        data += b"Data/b.unity3d\0" + b"\x22" * 16 + struct.pack(">I", 7)
        tags, files = g.parse_install(data)
        self.assertEqual(tags, {"Windows": b"\xc0", "enUS": b"\x40"})
        self.assertEqual(files, [("Data/a.unity3d", "11" * 16, 5), ("Data/b.unity3d", "22" * 16, 7)])

    def test_the_table_of_stored_keys(self):
        entry = b"\1\0" + struct.pack(">I", 9) + b"\xaa" * 16 + b"\xbb" * 16
        two = b"\2\0" + struct.pack(">I", 9) + b"\xcc" * 16 + b"\xdd" * 16 + b"\xee" * 16
        page = (entry + two).ljust(1024, b"\0")
        data = b"EN" + struct.pack(">BBBHHIIBI", 1, 16, 16, 1, 1, 1, 0, 0, 3) + b"z\0\0" + bytes(32) + page
        self.assertEqual(g.parse_encoding(data), {"aa" * 16: "bb" * 16, "cc" * 16: "dd" * 16})

    def test_an_archive_index(self):
        full = b"".join(bytes([i]) * 16 + struct.pack(">II", 30, 400 + i) for i in range(1, 171)).ljust(4096, b"\0")
        last = (b"\xab" * 16 + struct.pack(">II", 31, 900)).ljust(4096, b"\0")
        summary = (b"\xaa" * 16 + b"\1" * 8) + (b"\xab" * 16 + b"\2" * 8)
        found = list(g.parse_archive_index(full + last + summary + bytes(28)))
        self.assertEqual(len(found), 171)
        self.assertEqual((found[0], found[-1]), (("01" * 16, 401, 30), ("ab" * 16, 900, 31)))


class Choice(unittest.TestCase):
    def test_only_files_with_card_sounds_are_read(self):
        yes = ["soundotherminion_base_enus-51b13101-audio-0", "playsound_base_global-a1b2c3d4-audio-12"]
        yes += ["essential_base_global-audio-0"]
        no = ["soundmission_adventure_enus-4670aad5-audio-84", "musicexpansion_base_global-a95785c8-audio-3"]
        no += ["cardtexture_base_global-48ae08f3-texture-23", "soundspell_bgs_global-a95785c8-audio-1"]
        self.assertTrue(all(game_sounds.wanted(f"Data/Win/{n}.unity3d") for n in yes))
        self.assertFalse(any(game_sounds.wanted(f"Data/Win/{n}.unity3d") for n in no))


if __name__ == "__main__":
    unittest.main()
