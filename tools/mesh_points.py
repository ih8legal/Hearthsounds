"""Reads what the points of the game's meshes have: where they are, which way they face, and which bones hold them."""

import bisect
import itertools
import math
import random
import struct

from game_parts import Lists

# Unity's numbers for what a point can have
PLACE, NORMAL, WEIGHTS, HOLDERS = 0, 1, 12, 13
FORMS = {0: "f", 1: "e", 2: "B", 3: "b", 4: "H", 5: "h", 6: "B", 7: "b", 8: "H", 9: "h", 10: "I", 11: "i"}
WHOLE = {2: 255, 3: 127, 4: 65535, 5: 32767}  # These kinds stand for a share of one.


def columns(tree, points, channel):
    """What each point of a mesh has there, as a list of tuples, or None if this mesh doesn't have it."""
    layout, fields = Lists.layout(tree), tree["m_VertexData"]
    if channel not in layout:
        return None
    start, kind, each, _ = layout[channel]
    form = struct.Struct(f"<{fields['m_Channels'][channel]['dimension'] & 15}{FORMS[kind]}")
    rows = [form.unpack_from(points, start + each * i) for i in range(fields["m_VertexCount"])]
    return [tuple(n / WHOLE[kind] for n in row) for row in rows] if kind in WHOLE else rows


def held(tree, points):
    """{the number of a bone: (the middle of what it holds, how far that goes to each side)}"""
    holders = columns(tree, points, HOLDERS)
    if not holders:
        return {}
    weights = columns(tree, points, WEIGHTS) or itertools.repeat((1,))
    found = {}
    for place, own, much in zip(columns(tree, points, PLACE), holders, weights):
        for bone, weight in zip(own, much):
            if weight > 0:
                low, high = found.setdefault(bone, ([*place], [*place]))
                for axis, n in enumerate(place):
                    low[axis], high[axis] = min(low[axis], n), max(high[axis], n)
    return {
        bone: ([(a + b) / 2 for a, b in zip(low, high)], [(b - a) / 2 for a, b in zip(low, high)])
        for bone, (low, high) in sorted(found.items())
    }


def _less(a, b):
    return [x - y for x, y in zip(a, b)]


def _across(a, b):
    """The direction that both of these don't go in."""
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def scattered(places, faces, corners, many):
    """Points all over a mesh, always the same ones: [[x, y, z, and the direction that it faces there], ...]

    @param places: of its points, and `faces` is which way each of them faces, or None
    @param corners: three of the points for each of its triangles
    """
    triangles = list(zip(*[iter(corners)] * 3))
    crossed = [
        _across(_less(places[b], places[a]), _less(places[c], places[a])) if max(a, b, c) < len(places) else [0, 0, 0]
        for a, b, c in triangles
    ]
    large = [*itertools.accumulate(math.hypot(*cross) for cross in crossed)]
    if not large or not large[-1]:
        return []
    pick, out = random.Random(1), []
    for _ in range(many):
        which = min(bisect.bisect(large, pick.random() * large[-1]), len(large) - 1)
        first, second = sorted((pick.random(), pick.random()))
        shares = first, second - first, 1 - second
        own = triangles[which]
        place = [sum(share * places[at][axis] for share, at in zip(shares, own)) for axis in range(3)]
        face = [sum(share * faces[at][axis] for share, at in zip(shares, own)) for axis in range(3)] if faces else None
        face = face if face and math.hypot(*face) > 1e-6 else crossed[which]
        out.append([*place, *(n / (math.hypot(*face) or 1) for n in face)])
    return out


def corners_of(tree):
    """The points of a mesh's triangles, one after the other."""
    return [at for (at,) in struct.iter_unpack("<I" if tree["m_IndexFormat"] else "<H", bytes(tree["m_IndexBuffer"]))]
