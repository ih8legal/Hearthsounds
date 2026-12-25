"""Turns the things that the game puts a card together from into two plain lists: what to paint, and where the texts go.

The game keeps a "prefab" for each kind of card: a tree of things, each with a place relative to the one above it, and
some with a mesh that is painted with materials. A script at the top, the "Actor", says which thing has which purpose.
With that, each part of a card gets the conditions under which a card has it.

A frame is {"parts": [...], "texts": {...}}. A part has:

- mesh, first, count: which triangles to draw. See game_frames.py for meshes.
- at: 12 numbers, the first three rows of the matrix that puts the mesh in its place. X goes to the right, Z up, and Y
  towards the viewer. A card is about 2 wide and 3 high.
- paint: how its textures and colors make the picture. See PAINTS.
- textures: [texture, across, up, right, up] for each, the last four being how it is stretched and moved.
- color, second: the colors for the first and second texture.
- only: conditions that all have to be true for the card. See CONDITIONS.
- use: what the card itself puts in place of the first texture ("class", "art", "gem") or the second ("mark"), or of
  the color ("class color").
- split: where a card with two classes changes from one class's texture or color to the other's.

Parts are in the order in which they have to be drawn. What is further away comes first.
"""

import math

# The Actor's fields for things that not every card has.
CONDITIONS = {
    "m_eliteObject": "elite",
    "m_rarityFrameMesh": "gem",
    "m_rarityGemMesh": "gem",
    "m_rarityNoGemMesh": "no gem",
    "m_racePlateObject": "kind",
    "m_multiRacePlateObject": "kinds",
    "m_attackObject": "attack",
    "m_healthObject": "health",
    "m_armorObject": "armor",
    "m_cardRuneBanner": "runes",
    "m_tradeableBannerContainer": "tradeable",
    "m_forgeBannerContainer": "forge",
    "m_prepareBannerContainer": "prepare",
    "m_hearthstoneFactionBannerContainer": "faction",
    "m_multiclassRibbon": "classes",
}
TEXTS = {
    "m_costTextMesh": "cost",
    "m_attackTextMesh": "attack",
    "m_healthTextMesh": "health",
    "m_armorTextMesh": "armor",
    "m_nameTextMesh": "name",
    "m_powersTextMesh": "text",
    "m_raceTextMesh": "kind",
    "m_multiRaceTextMesh": "kinds",
}
# What the names of the game's paint programs mean here:
#
# - plain: the texture times the color.
# - two: the second texture over the first. See the app's CardPainter.
# - tint: the texture times the color, which is the class's.
# - gem: the texture, and light that moves over it where the texture's alpha says so.
# - shadow: darkens what is behind it.
# - clear: the texture with holes.
PAINTS = {
    "Custom/Card/UnlitTexture": "plain",
    "Custom/Card/UnlitTextureDualClass": "plain",
    "Custom/Card/UnlitTextureReflection": "plain",  # The reflections can't be seen from the front.
    "Hero/Unlit/Unlit_Texture": "bare",
    "Hero/Self-Illumin_Diffuse": "bare",
    "Custom/Card/Unlit_2Texture2uv": "two",
    "Custom/Card/Unlit_Portrait": "two",
    "Hero/Unlit/Unlit_2Texture2uv": "two",
    "Custom/Card/UnlitDualClassTextureTint": "tint",
    "Custom/Card/UnlitTextureTint": "tint",
    "Hero/Diffuse/DiffuseAlphaMaskScroller": "gem",
    "Hero/Multiply/Multiply": "shadow",
    "Hero/Particle/Particle Multiply": "shadow",
    "Hero/Unlit_Transparent": "clear",
}
FIRST, SECOND = "_MainTex", {"two": "_SecondTex", "gem": "_ScrollingTex"}


def times(a, b):
    """Two 3x4 matrices, one after the other."""
    return [
        sum(a[row * 4 + k] * b[k * 4 + column] for k in range(3)) + (a[row * 4 + 3] if column == 3 else 0)
        for row in range(3)
        for column in range(4)
    ]


NOWHERE = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]


def matrix(position, rotation, scale):
    """The matrix for a thing's place. The rotation is a quaternion."""
    x, y, z, w = rotation
    rows = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    return [n for row, p in zip(rows, position) for n in (*(r * s for r, s in zip(row, scale)), p)]


def walk(node, actor, at=NOWHERE, only=(), drawn=False):
    """(thing, its matrix, conditions, is it drawn) for everything that a card can have. `actor` is the script's fields."""
    purposes = [CONDITIONS[field] for field in CONDITIONS if _is(actor.get(field), node)]
    if not node["active"] and not purposes:
        return
    only = (*only, *(p for p in purposes if p not in only))
    drawn = drawn or bool(purposes)  # What a card doesn't always have can be switched off at first.
    yield node, at, only, drawn or node["drawn"]
    for below in node["below"]:
        yield from walk(below, actor, times(at, below["at"]), only, drawn)


def _is(reference, node):
    return bool(reference) and reference["m_PathID"] in node["ids"] and not reference["m_FileID"]


def rounded(numbers, digits=5):
    out = []
    for n in numbers:
        if not math.isfinite(n):
            raise ValueError("a number is missing")
        n = round(n, digits)
        out.append(int(n) if n == int(n) else n)
    return out
