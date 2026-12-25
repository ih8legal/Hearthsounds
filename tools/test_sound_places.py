import contextlib
import io
import struct
import unittest
import zlib

import game_sounds
import sound_places as s
import vorbis_headers

try:
    import lz4.block
except ImportError:  # only the job that reads the game installs it
    lz4 = None


def container(contents, piece=s.PIECE):
    """What Blizzard's server stores: a table, then pieces with a mark before each."""
    parts = [contents[i : i + piece] for i in range(0, len(contents), piece)]
    table = b"".join(struct.pack(">II16x", len(p) + 1, len(p)) for p in parts)
    header = b"BLTE" + struct.pack(">I", 12 + len(table)) + b"\x0f" + len(parts).to_bytes(3, "big")
    return header + table + b"".join(b"N" + p for p in parts)


def bundle(contents, files, packed=(), block=1000):
    """A Unity bundle with small blocks. `packed` says which of them are packed with LZ4."""
    parts = [contents[i : i + block] for i in range(0, len(contents), block)]
    stored = [lz4.block.compress(p, store_size=False) if i in packed else p for i, p in enumerate(parts)]
    table = bytes(16) + struct.pack(">I", len(parts))
    for i, (p, kept) in enumerate(zip(parts, stored)):
        table += struct.pack(">IIH", len(p), len(kept), s.LZ4_SLOW if i in packed else s.PLAIN)
    table += struct.pack(">I", len(files))
    for name, (at, size) in files.items():
        table += struct.pack(">qqI", at, size, 4) + name.encode() + b"\0"
    head = b"UnityFS\0" + struct.pack(">I", 8) + b"5.x.x\0" + b"6000.3.25f1\0"
    head += struct.pack(">qIII", 0, len(table), len(table), 0x240 | s.PLAIN)
    head = head.ljust(s._round_up(len(head)), b"\0") + table
    return head.ljust(s._round_up(len(head)), b"\0") + b"".join(stored)


def bank(sound, kind=s.VORBIS, checksum=701843367):
    extra = struct.pack("<II", 11 << 25 | 4 << 1, checksum) if checksum else b""
    headers = struct.pack("<Q", bool(checksum) | 9 << 1 | 500 << 34) + extra
    return b"FSB5" + struct.pack("<6I", 1, 1, len(headers), 0, len(sound), kind) + bytes(32) + headers + sound


CONTENTS = bytes(i * 7 % 251 ^ i >> 8 & 255 for i in range(200_000))


class Places(unittest.TestCase):
    def fetch(self, stored, place):
        """What the app does: one request, then unwrapping."""
        first, size = s.span(place)
        at = s.pieces_start(stored) + first
        return s.take(stored[at : at + size], place)

    def test_a_plain_sound_anywhere_in_a_bundle(self):
        stored = container(CONTENTS)
        edge = s.PIECE
        for at, size in [(0, 1), (0, edge), (edge - 1, 2), (edge, 1), (edge, edge), (10, 180_000), (199_999, 1)]:
            self.assertEqual(self.fetch(stored, [at, size]), CONTENTS[at : at + size], (at, size))

    def test_it_asks_for_nothing_extra(self):
        self.assertEqual(s.span([0, 100]), (1, 100))
        self.assertEqual(s.span([s.PIECE - 10, 20]), (s.PIECE - 9, 21))
        self.assertEqual(s.span([s.PIECE, 20]), (s.PIECE + 2, 20))

    def test_containers_the_app_cannot_read_are_left_out(self):
        self.assertEqual(s.pieces_start(container(CONTENTS)), 12 + 24 * 4)
        self.assertEqual(s.pieces_start(b"BLTE" + bytes(4) + b"Nsmall"), 8)
        self.assertIsNone(s.pieces_start(container(CONTENTS, piece=50_000)))
        self.assertIsNone(s.pieces_start(b"BLTE" + bytes(4) + b"Zpacked"))

    def test_sounds_in_a_bundle(self):
        data = bundle(CONTENTS, {"CAB-1": (0, 5_000), "CAB-1.resource": (5_000, 195_000)})
        blocks, files = s.read_bundle(data)
        self.assertEqual(files, {"CAB-1": 0, "CAB-1.resource": 5_000})
        for at, size in [(5_000, 10), (5_990, 3_000), (70_000, 100_000)]:
            place = s.find(blocks, at, size)
            self.assertEqual(len(place), 2)
            self.assertEqual(self.fetch(container(data), place), CONTENTS[at : at + size])

    @unittest.skipUnless(lz4, "needs lz4")
    def test_sounds_in_packed_blocks(self):
        easy = b"".join(bytes([i]) * 50 for i in range(200))
        data = bundle(easy, {"CAB-1.resource": (0, 10_000)}, packed=(0, 1, 2, 5))
        blocks, _ = s.read_bundle(data)
        for at, size in [(0, 10), (500, 1_000), (2_500, 1_500), (2_999, 2), (4_100, 1_500), (0, 10_000)]:
            place = s.find(blocks, at, size)
            self.assertEqual(len(place), 4 + 2 * len(range(at // 1000, (at + size - 1) // 1000 + 1)))
            self.assertEqual(self.fetch(container(data), place), easy[at : at + size], (at, size))
        self.assertEqual(len(s.find(blocks, 3_100, 1_500)), 2)

    def test_blocks_packed_some_other_way_are_left_out(self):
        blocks = [s.Block(0, 500, 0, 1000, 1), s.Block(500, 1000, 1000, 1000, s.LZ4)]
        self.assertIsNone(s.find(blocks, 10, 20))
        self.assertIsNone(s.find(blocks, 1_010, 20))

    def test_what_a_bank_holds(self):
        self.assertEqual(s.read_bank(bank(b"sound")), (s.VORBIS, 701843367))
        self.assertEqual(s.read_bank(bank(b"sound", kind=s.PCM_16, checksum=0) + bytes(9)), (s.PCM_16, 0))
        for broken in (bank(b"sound")[:-1], b"OggS" + bytes(80)):
            with self.assertRaises(ValueError):
                s.read_bank(broken)


class Headers(unittest.TestCase):
    def test_the_table_is_read_and_checked(self):
        numbers = "0x05,0x76,0x6f,\n    0x72,0x62,"
        name = f"{zlib.crc32(bytes([5, 0x76, 0x6F, 0x72, 0x62])):08x}"
        table = f"static const uint8_t vcb_{name}[] = {{\n    {numbers}\n}};\nstatic const int other[] = {{ 1 }};"
        self.assertEqual(vorbis_headers.parse(table), {int(name, 16): b"\x05vorb"})
        with self.assertRaises(ValueError):
            vorbis_headers.parse(table.replace("0x72", "0x73"))

    def test_only_sounds_with_a_known_header_keep_their_place(self):
        sounds = {"1": ["A", 7, 0, 10, 20], "2": ["B", 8, 0, 30, 20], "3": ["PCM", 0, 0, 50, 20], "4": ["None"]}
        found = {"sounds": sounds}
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            game_sounds.add_headers(found, {7: b"seven", 9: b"nine"})
        self.assertIn("Unknown Vorbis header 8: 1 sounds", printed.getvalue())
        self.assertEqual(found["headers"], {"7": "c2V2ZW4="})
        self.assertEqual(sounds, {"1": ["A", 7, 0, 10, 20], "2": ["B"], "3": ["PCM", 0, 0, 50, 20], "4": ["None"]})


if __name__ == "__main__":
    unittest.main()
