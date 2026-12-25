"""The Vorbis headers that the game leaves out of its sounds.

A Vorbis sound can't be decoded without the header that describes its codes. FMOD, the game's sound
system, ships the headers in its own code and only writes a header's checksum (CRC32) in each sound.
The vgmstream project (ISC license) collected them in a table. This reads its table at a fixed commit.
"""

import re
import zlib

from game_files import fetch

COMMIT = "cd98dc3337de202a7bf641a3e6e718546f1ecb99"
TABLE = f"https://raw.githubusercontent.com/vgmstream/vgmstream/{COMMIT}/src/coding/libs/vorbis_codebooks_fsb.h"
ENTRY = re.compile(r"\bvcb_([0-9a-f]{8})\[\]\s*=\s*\{([^}]*)\}")


def parse(table):
    """{checksum: header} from the table, which is C code."""
    headers = {}
    for name, numbers in ENTRY.findall(table):
        header = bytes(int(n, 16) for n in numbers.replace(",", " ").split())
        if zlib.crc32(header) != int(name, 16):
            raise ValueError(f"header {name} doesn't match its checksum")
        headers[int(name, 16)] = header
    return headers


def download():
    return parse(fetch(TABLE).decode())
