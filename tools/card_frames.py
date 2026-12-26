"""Turns the things that the game puts a card together from into two plain lists: what to paint, and where the texts go.

The game keeps a "prefab" for each kind of card: a tree of things, each with a place relative to the one above it, and
some with a mesh that is painted with materials. A script at the top, the "Actor", says which thing has which purpose.
With that, each part of a card gets the conditions under which a card has it.

A thing in the tree is a dict with its name, whether it is active and drawn, its place ("at"), its mesh, its
materials, its scripts as (name, fields), the numbers of the thing and everything on it ("ids"), and what is below it.
It can also have conditions of its own ("only").

A frame is {"parts": [...], "texts": {...}}. A part has:

- mesh, piece: which mesh, and which piece of it. See game_frames.py.
- at: 12 numbers, the first three rows of the matrix that puts the mesh in its place. X goes to the right, Z up, and Y
  towards the viewer. A card is about 2 wide and 3 high.
- paint: how its textures and colors make the picture. See PAINTS.
- textures: [texture, width, height, right, up] for each. The last four say which part of the texture it is. The
  texture is -1 if the card has its own in this place.
- colors: the colors that go with the textures.
- only: conditions that all have to be true for the card. See CONDITIONS.
- use: what the card itself puts in place of a texture or color:
  - class, art, rune 1 to 3, faction icon, faction banner: the first texture
  - backdrop: the same, for what is behind the scene of a diamond card
  - mark: the second texture, with its set's icon
  - gem: the part of the first texture, and the color, by rarity
  - class color: the color
  - model: the picture of a diamond card's scene. The mesh lies partly over the frame, so the figure can reach out.
- split: where a card with two classes changes from one class's texture to the other's.

What can be seen through comes last. The rest is in no special order, so it takes a depth buffer to draw them.

A text has:

- at: like a part's. The text is in the middle of its place.
- width, height: how much room it has.
- size, smallest: how high its letters are, and how small they may become so that it fits.
- share: how much of the width its lines may take, if that isn't all of it.
- fills: its letters are as large as they can be in this room, but not larger than "size".
- lines: the distance between lines, compared with the usual one.
- font, color
- outline, outlineColor: how wide its outline is, compared with the size.
- wraps: whether it can have more than one line.
- cut: [width, height] of the two corners it stays out of, as shares of its room.
- cutAtTop: whether those are the upper corners.
- mesh: the text is painted on this mesh instead of a flat place, because its line is bent. "at" is the mesh's then.

Some of a text's numbers differ by language. These are for English.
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
    "m_manaObject": "cost",
    "m_cardRuneBanner": "runes",
    "m_tradeableBannerContainer": "tradeable",
    "m_forgeBannerContainer": "forge",
    "m_prepareBannerContainer": "prepare",
    "m_hearthstoneFactionBannerContainer": "faction",
    "m_multiclassRibbon": "classes",
    "m_portraitMeshRTT": "model",
    "m_portraitMeshRTT_background": "model",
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
# - bare: only the texture.
# - two: the second texture darkens or lightens the first.
# - tint: the texture times the color of the card's class.
# - gem: the texture, and some light in this color where the texture's alpha says so.
# - shadow: darkens what is behind it where the texture's alpha says so, down to the texture plus the color.
# - stain: the same, but down to the texture times the color.
# - clear: the texture with holes.
# - add: light on what is behind it.
PAINTS = {
    "Custom/Card/UnlitTexture": "plain",
    "Custom/Card/UnlitTextureDualClass": "plain",
    "Custom/Card/UnlitTextureReflection": "plain",  # The reflections can't be seen from the front.
    "Hero/Self-Illumin_Diffuse": "plain",
    "Hero/Unlit/Unlit_Texture": "bare",
    "Custom/Card/Unlit_2Texture2uv": "two",
    "Custom/Card/Unlit_Portrait": "two",
    "Hero/Unlit/Unlit_2Texture2uv": "two",
    "Custom/Card/Unlit_Desaturate_2Texture2uv": "two",
    "Custom/Card/UnlitDualClassTextureTint": "tint",
    "Custom/Card/UnlitTextureTint": "tint",
    "Hero/Diffuse/DiffuseAlphaMaskScroller": "gem",
    "Hero/Multiply/Multiply": "shadow",
    "Hero/Particle/Particle Multiply": "stain",
    "Hero/Unlit_Transparent": "clear",
    # Only diamond cards have these. The first one also has layers that move a little.
    "Uber/UberCardBack": "plain",
    "Custom/Card/Unlit_2Texture2uv_DiamondBG": "two",
    "Hero/Additive/Additive": "add",
}
# Of the "two" kind, but this one only darkens.
ONLY_DARKER = "Custom/Card/Unlit_Desaturate_2Texture2uv"
SEE_THROUGH = {"shadow", "stain", "clear", "add"}
COLORS = {"bare": [], "two": ["_Color", "_SecondTint"], "gem": ["_tint"]}  # and "_Color" for the others
# The uses that replace the first and the second texture.
OWN_TEXTURES = [
    {"class", "art", "rune 1", "rune 2", "rune 3", "faction icon", "faction banner", "backdrop"},
    {"mark"},
]
# A letter's size in the game is the product of two numbers, of which TextMesh takes a tenth and the game's own text
# script another hundredth.
LETTER = 0.1 * 0.01
ENGLISH = 0  # the game's number for this language, as it is spoken in the US
SMALLER = 0.95  # what the game multiplies the size by until a text fits
NOWHERE = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]


def times(a, b):
    """Two 3x4 matrices, one after the other."""
    return [
        sum(a[row * 4 + k] * b[k * 4 + column] for k in range(3)) + (a[row * 4 + 3] if column == 3 else 0)
        for row in range(3)
        for column in range(4)
    ]


def matrix(position, rotation, scale):
    """The matrix for a thing's place. The rotation is a quaternion."""
    x, y, z, w = rotation
    rows = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    return [n for row, p in zip(rows, position) for n in (*(r * s for r, s in zip(row, scale)), p)]


def rounded(numbers, digits=5):
    out = [round(n, digits) for n in numbers]
    if not all(map(math.isfinite, out)):
        raise ValueError("not a number")
    return [int(n) if n == int(n) else n for n in out]


def everything(node):
    """A thing and all that is below it."""
    yield node
    for below in node["below"]:
        yield from everything(below)


def actor_of(tree):
    return next(fields for name, fields in tree["scripts"] if name == "Actor")


def purposes(tree):
    """What the scripts say about things, by the numbers of the things and their scripts: ({number: condition},
    {number: use})."""
    actor = actor_of(tree)
    conditions = {actor[field]["m_PathID"]: name for field, name in CONDITIONS.items() if field in actor}
    uses, slots = {}, {}
    scripts = [(node, name, fields) for node in everything(tree) for name, fields in node["scripts"]]
    for _, name, fields in scripts:
        if name == "CardRuneBanner":
            for i, layout in enumerate(fields["m_runeSlotVisuals"], 1):
                conditions[layout["m_PathID"]] = f"{i} runes"
        elif name == "RuneSlotVisual":
            slots |= {slot["m_PathID"]: i for i, slot in enumerate(fields["m_deckRuneSlots"], 1)}
    for node, name, fields in scripts:
        if name == "Rune":
            number = next((slots[i] for i in node["ids"] if i in slots), None)
            uses[fields["m_runeRenderer"]["m_PathID"]] = f"rune {number}"
    conditions.pop(0, None)
    return conditions, uses


def walk(node, conditions, at=NOWHERE, only=()):
    """(thing, matrix, conditions, is it drawn) for everything that a card can have."""
    own = [*(conditions[i] for i in node["ids"] if i in conditions), *node.get("only", ())]
    if not node["active"] and not own:
        return
    only = (*only, *(name for name in dict.fromkeys(own) if name not in only))
    # What not every card has can be switched off at first. That doesn't go for what is below it.
    yield node, at, only, node["drawn"] or bool(own)
    for below in node["below"]:
        yield from walk(below, conditions, times(at, below["at"]), only)


def frame(tree, materials, classes, marks, around_art=False):
    """A frame from its tree. `materials` has the fields of each material, `classes` all textures that a class can
    have, and `marks` the icons in the place of the card sets'.

    The front of a card has its class's texture. The same goes for what is around the art if `around_art` is true."""
    parts, texts, places = [], {}, {}
    actor = actor_of(tree)
    conditions, uses = purposes(tree)

    def is_the(field, node, piece=0, wanted=None):
        reference = actor.get(field)
        found = bool(reference) and not reference["m_FileID"] and reference["m_PathID"] in node["ids"]
        return found and (wanted is None or piece == actor[wanted])

    things = list(walk(tree, conditions))
    for node, at, _, _ in things:
        places |= {number: (node["mesh"], at) for number in node["ids"]}
    for node, at, only, drawn in things:
        for field, name in TEXTS.items():
            if is_the(field, node):
                texts[name] = _text(next(f for n, f in node["scripts"] if n == "UberText"), at, places)
        if not node["mesh"] or not drawn:
            continue
        for piece, key in enumerate(node["materials"]):
            material = materials.get(key)
            paint = material and PAINTS.get(material["shader"])
            if not paint or is_the("m_cardMesh", node, piece, "m_cardBackMatIdx"):
                continue
            part = {"mesh": node["mesh"], "piece": piece, "at": rounded(at), "paint": paint}
            part |= _paint(paint, material)
            first, second = [*(t and t[0] for t in part["textures"]), None][:2]
            use = [uses[i] for i in node["ids"] if i in uses]
            colored = is_the("m_cardMesh", node, piece, "m_cardFrontMatIdx")
            colored |= around_art and is_the("m_portraitMesh", node, piece, "m_portraitFrameMatIdx")
            if is_the("m_portraitMeshRTT", node):
                use.append("model")
            elif is_the("m_portraitMeshRTT_background", node):
                use.append("backdrop")
            if is_the("m_portraitMesh", node, piece, "m_portraitMatIdx"):
                use.append("art")
            elif colored and first in classes:
                use.append("class")
                part["split"] = round(material["floats"].get("_MiddleValue", 0.5), 5)
            if "faction" in only and paint in ("bare", "clear"):
                use.append("faction icon" if paint == "clear" else "faction banner")
            if marks & {first, second}:
                use.append("mark")
            if is_the("m_cardMesh", node, piece, "m_premiumRibbon"):
                use.append("class color")
            if is_the("m_rarityGemMesh", node):
                use.append("gem")
            for i, texture in enumerate(part["textures"]):
                if texture and OWN_TEXTURES[i].intersection(use):
                    texture[0] = -1
            if only:
                part["only"] = list(only)
            if use:
                part["use"] = use
            parts.append((paint in SEE_THROUGH, at[7], part))
    parts.sort(key=lambda part: part[:2])
    return {"parts": [part for *_, part in parts], "texts": texts}


def _paint(paint, material):
    slots = ["_MainTex", "_SecondTex"][: 2 if paint == "two" else 1]
    colors = [rounded(material["colors"].get(name, (1, 1, 1, 1))) for name in COLORS.get(paint, ["_Color"])]
    if paint == "two":  # The strength goes with the second color's alpha.
        colors[1][3] = rounded([min(colors[1][3] * material["floats"].get("_BlendIntensity", 1), 1)])[0]
        if material["shader"] == ONLY_DARKER:
            colors[1][:3] = [c / 2 for c in colors[1][:3]]
    return {"textures": [texture_of(material, slot) for slot in slots], "colors": colors}


def texture_of(material, slot="_MainTex"):
    """[texture, width, height, right, up], or None."""
    found = material["textures"].get(slot)
    return [found[0], *rounded((*found[1], *found[2]))] if found else None


def _text(fields, at, places):
    size = fields["m_FontSize"] * fields["m_CharacterSize"] * LETTER
    text = {
        "at": at,
        "width": fields["m_Width"],
        "height": fields["m_Height"],
        "size": size,
        "lines": fields["m_LineSpacing"],
        "font": fields["font"],
        "color": _color(fields["m_TextColor"]),
    }
    if fields["m_ResizeToFit"]:
        text["smallest"] = size * fields["m_MinFontSize"] / fields["m_FontSize"]
    if fields["m_ResizeToFitAndGrow"]:
        text["fills"] = True
    if fields["m_RenderToTexture"]:
        text["size"] *= SMALLER  # They always come out one step smaller. That's from Blizzard's own pictures of cards.
        mesh, place = places.get(fields["m_RenderOnObject"]["m_PathID"], (None, None))
        if mesh:
            text |= {"mesh": mesh, "at": place}
    if fields["m_WordWrap"]:
        text["wraps"] = True
    if fields["m_Outline"]:
        text["outline"] = fields["m_OutlineSize"] / fields["m_FontSize"]
        text["outlineColor"] = _color(fields["m_OutlineColor"])
    if fields["m_Underwear"]:
        text["cut"] = [fields["m_UnderwearWidth"], fields["m_UnderwearHeight"]]
        text["cutAtTop"] = bool(fields["m_UnderwearFlip"])
    for own in fields["m_LocalizedSettings"]["m_LocaleAdjustments"]:
        if own["m_Locale"] == ENGLISH:
            text["width"] = own["m_Width"] or text["width"]
            text["height"] = own["m_Height"] or text["height"]
            text["size"] *= own["m_FontSizeModifier"]
            text["lines"] *= own["m_LineSpaceModifier"]
            if own["m_ResizeToFitWidthModifier"] != 1:
                text["share"] = own["m_ResizeToFitWidthModifier"]
            x, y, z = own["m_PositionOffset"].values()
            text["at"] = times(text["at"], [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z])

    def short(value):
        if isinstance(value, list):
            return [short(v) for v in value]
        return rounded([value])[0] if isinstance(value, float) else value

    return {key: short(value) for key, value in text.items()}


def _color(color):
    return rounded(color.values())
