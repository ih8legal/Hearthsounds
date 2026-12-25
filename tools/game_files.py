"""Reads single files of the current Hearthstone version from Blizzard's download server.

The game is stored there as separate files, so nothing has to be installed or run. This follows
the same steps as Blizzard's launcher: version, then the build's file list, then each file.
The file formats are described at https://wowdev.wiki/TACT.
"""

import concurrent.futures
import hashlib
import http.client
import math
import struct
import time
import urllib.request
import zlib

UA = "Hearthsounds/0.1 (+https://github.com/ih8legal/Hearthsounds)"
PATCH_SERVER = "https://us.version.battle.net/v2/products/hsb"
REGION = "us"
INDEX_BLOCK, INDEX_ENTRY, INDEX_SUMMARY, INDEX_FOOTER = 4096, 24, 24, 28


def fetch(*urls, start=None, size=None):
    """Reads a file from the first of these servers that gives it, going around them up to three times."""
    headers = {"User-Agent": UA}
    if start is not None:
        headers["Range"] = f"bytes={start}-{start + size - 1}"
    for wait in (2, 6, None):
        codes = []
        for url in urls:
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
                    return response.read()
            except (OSError, http.client.HTTPException) as e:  # refused, timed out, cut off halfway
                problem = e
                codes.append(getattr(e, "code", None))
        if wait is None or all(code in (403, 404) for code in codes):
            raise problem
        time.sleep(wait)


def unpack(data):
    """The contents of a "BLTE" container: one or more blocks, each plain or zlib-compressed."""
    if data[:4] != b"BLTE":
        raise ValueError("not a BLTE file")

    def block(b):
        if b[:1] == b"N":
            return b[1:]
        if b[:1] == b"Z":
            return zlib.decompress(b[1:])
        raise ValueError(f"unknown block type {b[:1]!r}")

    header = int.from_bytes(data[4:8], "big")
    if not header:
        return block(data[8:])
    count = int.from_bytes(data[9:12], "big")
    out, at = [], header
    for i in range(count):
        size = int.from_bytes(data[12 + 24 * i : 16 + 24 * i], "big")
        out.append(block(data[at : at + size]))
        at += size
    return b"".join(out)


def parse_install(data):
    """The build's file list: ({tag: bits}, [(name, content key, size)])."""
    if data[:2] != b"IN":
        raise ValueError("not an install list")
    _, key_size, tag_count, file_count = struct.unpack(">BBHI", data[2:10])
    at, width, tags, files = 10, math.ceil(file_count / 8), {}, []
    for _ in range(tag_count):
        end = data.index(b"\0", at)
        tags[data[at:end].decode()] = data[end + 3 : end + 3 + width]
        at = end + 3 + width
    for _ in range(file_count):
        end = data.index(b"\0", at)
        key = data[end + 1 : end + 1 + key_size].hex()
        size = int.from_bytes(data[end + 1 + key_size : end + 5 + key_size], "big")
        files.append((data[at:end].decode(), key, size))
        at = end + 5 + key_size
    return tags, files


def parse_encoding(data):
    """{content key: the key the file is stored under}."""
    if data[:2] != b"EN":
        raise ValueError("not an encoding table")
    _, content, stored, page_kb, _, pages, _, _, specs = struct.unpack(">BBBHHIIBI", data[2:22])
    at, out = 22 + specs + pages * 2 * content, {}
    for _ in range(pages):
        page, at = data[at : at + page_kb * 1024], at + page_kb * 1024
        p = 0
        while p + 6 + content + stored <= len(page) and page[p]:
            key = page[p + 6 : p + 6 + content].hex()
            out[key] = page[p + 6 + content : p + 6 + content + stored].hex()
            p += 6 + content + stored * page[p]
    return out


def parse_archive_index(data):
    """Yields (stored key, start, size) for the files inside one archive.

    After the blocks of entries come a last key and a checksum for each block, then a footer.
    """
    blocks = (len(data) - INDEX_FOOTER) // (INDEX_BLOCK + INDEX_SUMMARY)
    for block in range(0, blocks * INDEX_BLOCK, INDEX_BLOCK):
        for at in range(block, block + INDEX_BLOCK - INDEX_ENTRY + 1, INDEX_ENTRY):
            size, start = struct.unpack(">II", data[at + 16 : at + 24])
            if size:
                yield data[at : at + 16].hex(), start, size


def secure_servers(row):
    """The servers to read from, out of a line like us|tpr/hs|one two|http://one/?maxhosts=4 https://two/?maxhosts=4.

    Only secure ones: the app goes where this list says, so nobody on the way may change it.
    """
    _, path, _, servers = row[:4]
    found = [f"{s.split('?')[0]}{path}/" for s in servers.split() if s.startswith("https://")]
    if not found:
        raise ValueError("Blizzard lists no secure servers")
    return found


def check(file, data):
    name, content_key, _ = file
    if hashlib.md5(data).hexdigest() != content_key:
        raise ValueError(f"{name} arrived damaged")
    return data


class Game:
    def __init__(self):
        versions = self._row("/versions")
        self._build, self._cdn, self.version = versions[1], versions[2], versions[5]

    @staticmethod
    def _row(page):
        for line in fetch(PATCH_SERVER + page).decode().splitlines():
            if line.startswith(REGION + "|"):
                return line.split("|")
        raise ValueError(f"no {REGION} entry in {page}")

    def _item(self, kind, key, suffix="", start=None, size=None):
        place = f"{kind}/{key[:2]}/{key[2:4]}/{key}{suffix}"
        return fetch(*(server + place for server in self._servers), start=start, size=size)

    def _config(self, key):
        lines = self._item("config", key).decode().splitlines()
        return dict(line.split(" = ", 1) for line in lines if " = " in line)

    def open(self, *tags):
        """Gets the file list for a platform and language, such as "Windows" and "enUS"."""
        self._servers = secure_servers(self._row("/cdns"))
        # Where anyone can read a stored file: one of these, then two pairs from its key, then the key.
        self.servers = [server + "data/" for server in self._servers]
        build = self._config(self._build)
        bits, files = parse_install(unpack(self._item("data", build["install"].split()[1])))
        self._stored = parse_encoding(unpack(self._item("data", build["encoding"].split()[1])))
        self.files = [f for i, f in enumerate(files) if all(bits[t][i // 8] >> (7 - i % 8) & 1 for t in tags)]
        archives = self._config(self._cdn)["archives"].split()
        self._places = {}
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for archive, data in zip(archives, pool.map(lambda a: self._item("data", a, ".index"), archives)):
                for key, start, size in parse_archive_index(data):
                    self._places[key] = (archive, start, size)
        return self

    def where(self, file):
        """Where a file is stored: (key, start, size). One with a key of its own has no size."""
        key = self._stored[file[1]]
        return self._places.get(key, (key, 0, None))

    def start(self, file, size):
        """The first bytes of a file the way it is stored."""
        key, begins, whole = self.where(file)
        return self._item("data", key, "", begins, min(size, whole or size))

    def download(self, file):
        """A file the way it is stored. See unpack()."""
        key, start, size = self.where(file)
        return self._item("data", key) if size is None else self._item("data", key, "", start, size)

    def read(self, file):
        return check(file, unpack(self.download(file)))
