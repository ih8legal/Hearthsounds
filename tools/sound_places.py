"""Works out which few bytes of the game's files hold one sound.

A sound is wrapped three times. Going through the layers once here lets the app fetch a single
sound, usually about 30 KB, without the megabytes around it:

1. Blizzard's container ("BLTE"). Sound files are stored in pieces of 64 KB, and before each piece
   comes a one-byte mark that says "not packed".
2. A Unity bundle ("UnityFS"). Its contents are cut into blocks of 128 KB. Most blocks with sound
   are stored as they are, and a few are packed with LZ4.
3. An FMOD sound bank ("FSB5") with one sound in it, nearly always Vorbis without the header that
   describes its codes. The bank names that header by its checksum. See vorbis_headers.py.

A sound's place is a list of numbers that skips layers 1 and 2:

    [start, stored]                                  plain
    [start, stored, skip, size, stored 1, size 1, stored 2, size 2, ...]    in packed blocks

`start` and `stored` say where it is in the bundle, not counting the marks. A sound in packed
blocks needs the whole blocks. They are unpacked one by one (a block is plain if both its sizes are
the same), and the sound is the `size` bytes after the first `skip`. GamePlace in the app's
GameFiles.kt follows these steps.

The pictures that golden and signature art is made of have places like this too. They lie in a
bundle as they are, without a third layer. See game_art.py.
"""

import collections
import struct

PIECE = 65536
PLAIN, LZ4, LZ4_SLOW = 0, 2, 3
PCM_16, VORBIS = 2, 15

Block = collections.namedtuple("Block", "start stored at size kind")  # `at` is its place in the contents


def lz4_unpack(data, size):
    import lz4.block

    return lz4.block.decompress(data, uncompressed_size=size)


def pieces_start(data, whole=True):
    """Where a container's pieces start, or None if they aren't all plain and of the usual size. If `data` is only
    the start of the container, not `whole`, the table alone has to do for the rest."""
    header = int.from_bytes(data[4:8], "big")
    if not header:
        return 8 if data[8:9] == b"N" and len(data) - 9 <= PIECE else None
    count = int.from_bytes(data[9:12], "big")
    at = header
    for i in range(count):
        stored, size = struct.unpack(">II", data[12 + 24 * i : 20 + 24 * i])
        full = size == PIECE or (i == count - 1 and size < PIECE)
        plain = data[at : at + 1] == b"N" or (at >= len(data) and not whole)
        if not plain or stored != size + 1 or not full:
            return None
        at += stored
    return header


def without_marks(pieces):
    """The contents of a container, from where its pieces start."""
    return b"".join(pieces[at + 1 : at + 1 + PIECE] for at in range(0, len(pieces), PIECE + 1))


def read_bundle(data):
    """The layout of a Unity bundle: its blocks, and where each of its files starts in the contents."""
    if data[:8] != b"UnityFS\0":
        raise ValueError("not a Unity bundle")
    version = int.from_bytes(data[8:12], "big")
    at = data.index(b"\0", 12) + 1
    at = data.index(b"\0", at) + 1
    _, packed, size, flags = struct.unpack(">qIII", data[at : at + 20])
    at += 20
    if version >= 7:
        at = _round_up(at)
    if flags & 0x80:  # the table is at the end
        table, start = data[len(data) - packed :], at
    else:
        table, start = data[at : at + packed], at + packed
    if flags & 0x200:
        start = _round_up(start)
    kind = flags & 0x3F
    if kind in (LZ4, LZ4_SLOW):
        table = lz4_unpack(table, size)
    elif kind != PLAIN:
        raise ValueError(f"the bundle's table is packed in an unknown way ({kind})")

    at = 16  # after a checksum
    count = int.from_bytes(table[at : at + 4], "big")
    at += 4
    blocks, contents = [], 0
    for _ in range(count):
        size, stored, flags = struct.unpack(">IIH", table[at : at + 10])
        blocks.append(Block(start, stored, contents, size, flags & 0x3F))
        at, start, contents = at + 10, start + stored, contents + size
    count = int.from_bytes(table[at : at + 4], "big")
    at += 4
    files = {}
    for _ in range(count):
        begins = int.from_bytes(table[at : at + 8], "big")
        end = table.index(b"\0", at + 20)
        files[table[at + 20 : end].decode()] = begins
        at = end + 1
    return blocks, files


def _round_up(n):
    return (n + 15) & ~15


def contents(data, blocks, at, size):
    """`size` bytes from `at` in a bundle's contents. `data` has to reach far enough into the bundle."""
    inside = [b for b in blocks if b.at < at + size and b.at + b.size > at]
    stored = [(b, data[b.start : b.start + b.stored]) for b in inside]
    joined = b"".join(part if b.kind == PLAIN else lz4_unpack(part, b.size) for b, part in stored)
    return joined[at - inside[0].at :][:size]


def find(blocks, at, size):
    """The place of `size` bytes from `at` in a bundle's contents, or None if the app couldn't unpack them."""
    inside = [b for b in blocks if b.at < at + size and b.at + b.size > at]
    first = inside[0]
    if all(b.kind == PLAIN for b in inside):
        return [first.start + at - first.at, size]
    place = [first.start, sum(b.stored for b in inside), at - first.at, size]
    for b in inside:
        # The app tells packed from plain by comparing the sizes.
        if b.kind not in (PLAIN, LZ4, LZ4_SLOW) or (b.kind == PLAIN) != (b.stored == b.size):
            return None
        place += [b.stored, b.size]
    return place


def span(place):
    """The part of the container to ask for, counted from the first piece: (start, size)."""
    start, stored = place[:2]
    first = start + start // PIECE + 1
    end = start + stored - 1
    return first, end + end // PIECE + 2 - first


def take(download, place):
    """The sound, from the bytes that span() asked for."""
    start, stored = place[:2]
    out, at, left = [], 0, PIECE - start % PIECE
    while at < len(download):
        out.append(download[at : at + left])
        at, left = at + left + 1, PIECE
    data = b"".join(out)
    if len(data) != stored:
        raise ValueError("the wrong number of bytes")
    if len(place) == 2:
        return data
    skip, size, *blocks = place[2:]
    out, at = [], 0
    for packed, real in zip(blocks[::2], blocks[1::2]):
        part = data[at : at + packed]
        out.append(part if packed == real else lz4_unpack(part, real))
        at += packed
    return b"".join(out)[skip : skip + size]


def read_bank(sound):
    """What a sound bank holds: (format, checksum of its Vorbis header or 0). Checks that it is whole."""
    if sound[:4] != b"FSB5":
        raise ValueError("not a sound bank")
    version, count, headers, names, size, kind = struct.unpack("<6I", sound[4:28])
    at = 60 if version else 64
    if count != 1 or at + headers + names + size > len(sound):
        raise ValueError("not one whole sound")
    more = sound[at] & 1
    at += 8
    checksum = 0
    while more:
        word = int.from_bytes(sound[at : at + 4], "little")
        more, length, about = word & 1, word >> 1 & 0xFFFFFF, word >> 25
        if about == 11:
            checksum = int.from_bytes(sound[at + 4 : at + 8], "little")
        at += 4 + length
    return kind, checksum
