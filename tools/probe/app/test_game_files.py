import http.client
import io
import struct
import unittest
import urllib.error
import zlib
from unittest import mock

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


class Servers(unittest.TestCase):
    """`answers` is what each request in turn gets: contents, or an error to raise."""

    def ask(self, *urls, answers, **place):
        asked = []

        def urlopen(request, timeout):
            asked.append((request.full_url, request.get_header("Range")))
            answer = answers[len(asked) - 1]
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(answer)

        with mock.patch("urllib.request.urlopen", urlopen), mock.patch("time.sleep"):
            try:
                return g.fetch(*urls, **place), asked
            except Exception as e:
                return e, asked

    @staticmethod
    def refusal(code):
        return urllib.error.HTTPError("http://a", code, "", {}, None)

    def test_any_trouble_with_one_server_moves_on_to_the_next(self):
        troubles = [
            urllib.error.URLError("no route"),
            TimeoutError("stalled"),
            ConnectionResetError("cut off"),
            http.client.IncompleteRead(b"half"),
            self.refusal(404),
            self.refusal(503),
        ]
        for trouble in troubles:
            found, asked = self.ask("http://a", "http://b", answers=[trouble, b"file"])
            self.assertEqual((found, [a[0] for a in asked]), (b"file", ["http://a", "http://b"]), trouble)

    def test_it_gives_up_after_three_rounds(self):
        found, asked = self.ask("http://a", "http://b", answers=[TimeoutError("stalled")] * 6)
        self.assertIsInstance(found, TimeoutError)
        self.assertEqual(len(asked), 6)

    def test_a_file_no_server_has_is_not_asked_for_again(self):
        found, asked = self.ask("http://a", "http://b", answers=[self.refusal(404), self.refusal(403)])
        self.assertIsInstance(found, urllib.error.HTTPError)
        self.assertEqual(len(asked), 2)

    def test_part_of_a_file(self):
        _, asked = self.ask("http://a", answers=[b"part"], start=100, size=50)
        self.assertEqual(asked, [("http://a", "bytes=100-149")])


class Choice(unittest.TestCase):
    def test_only_files_with_card_sounds_are_read(self):
        yes = ["soundotherminion_base_enus-51b13101-audio-0", "playsound_base_global-a1b2c3d4-audio-12"]
        yes += ["essential_base_global-audio-0"]
        no = ["soundmission_adventure_enus-4670aad5-audio-84", "musicexpansion_base_global-a95785c8-audio-3"]
        no += ["cardtexture_base_global-48ae08f3-texture-23", "soundspell_bgs_global-a95785c8-audio-1"]
        self.assertTrue(all(game_sounds.wanted(f"Data/Win/{n}.unity3d") for n in yes))
        self.assertFalse(any(game_sounds.wanted(f"Data/Win/{n}.unity3d") for n in no))


class SecureServers(unittest.TestCase):
    def test_only_secure_ones_are_used(self):
        servers = "http://one.example/?maxhosts=4 https://two.example/?maxhosts=4&fallback=1 https://three.example/"
        row = ["us", "tpr/hs", "one.example two.example", servers, "tpr/configs/data"]
        self.assertEqual(g.secure_servers(row), ["https://two.example/tpr/hs/", "https://three.example/tpr/hs/"])
        with self.assertRaises(ValueError):
            g.secure_servers(["us", "tpr/hs", "one.example", "http://one.example/"])


if __name__ == "__main__":
    unittest.main()
