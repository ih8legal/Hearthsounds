"""Turns the things that the game puts a card together from into two plain lists: what to paint, and where the texts go.

The game keeps a "prefab" for each kind of card: a tree of things, each with a place relative to the one above it, and
some with a mesh that is painted with materials. A script at the top, the "Actor", says which thing has which purpose.
With that, each part of a card gets the conditions under which a card has it.

A frame is {"parts": [...], "texts": {...}}. A part has:

- mesh, piece: which mesh, and which piece of it. See game_frames.py.
- at: 12 numbers, the first three rows of the matrix that puts the mesh in its place. X goes to the right, Z up, and Y
  towards the viewer. A card is about 2 wide and 3 high.
- paint: how its textures and colors make the picture. See PAINTS.
- textures: [texture, width, height, right, up] for each. The last four say which part of the texture it is.
- colors: the colors that go with the textures.
- only: conditions that all have to be true for the card. See CONDITIONS.
- use: what the card itself puts in place of a texture or color. "class" is its class's texture and "art" its art, both
  for the first texture. "mark" is its set's icon, for the second. "class color" and "gem" are for the first color.
- split: where a card with two classes changes from one class's texture to the other's.

A text has:

- at: like a part's. The text is in the middle of its place.
- width, height: how much room it has.
- size, smallest: how high its letters are, and how small they may become so that it fits.
- lines: the distance between lines, compared with the usual one.
- font, color, bold: bold is how much wider bold letters become.
- outline: [its width, its color].
- wraps: whether it can have more than one line.
- cut: [width, height, at the top] of the two corners it stays out of, as shares of its room.
- mesh: the text is painted on this mesh instead of a flat place, because its lines are bent.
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
# - bare: only the texture.
# - two: the second texture darkens or lightens the first.
# - tint: the texture times the color of the card's class.
# - gem: the texture, and some light in this color where the texture's alpha says so.
# - shadow: darkens what is behind it. The color is how much light it leaves at least.
# - stain: darkens what is behind it, where the texture's alpha says so.
# - clear: the texture with holes.
PAINTS = {
    "Custom/Card/UnlitTexture": "plain",
    "Custom/Card/UnlitTextureDualClass": "plain",
    "Custom/Card/UnlitTextureReflection": "plain",  # The reflections can't be seen from the front.
    "Hero/Self-Illumin_Diffuse": "plain",
    "Hero/Unlit/Unlit_Texture": "bare",
    "Custom/Card/Unlit_2Texture2uv": "two",
    "Custom/Card/Unlit_Portrait": "two",
    "Hero/Unlit/Unlit_2Texture2uv": "two",
    "Custom/Card/UnlitDualClassTextureTint": "tint",
    "Custom/Card/UnlitTextureTint": "tint",
    "Hero/Diffuse/DiffuseAlphaMaskScroller": "gem",
    "Hero/Multiply/Multiply": "shadow",
    "Hero/Particle/Particle Multiply": "stain",
    "Hero/Unlit_Transparent": "clear",
}
# How large a letter is: TextMesh takes a tenth of its two sizes, and the game's own text script another hundredth.
LETTER = 0.1 * 0.01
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


def purposes(tree, actor):
    """What the scripts say about things, by the numbers of the things and their scripts: ({number: condition},
    {number: use}). `actor` has the main script's fields."""
    conditions = {actor[field]["m_PathID"]: name for field, name in CONDITIONS.items() if field in actor}
    uses = {}
    slots = {}
    for node in _all(tree):
        for name, fields in node["scripts"]:
            if name == "CardRuneBanner":
                for i, layout in enumerate(fields["m_runeSlotVisuals"], 1):
                    conditions[layout["m_PathID"]] = f"{i} runes"
            elif name == "RuneSlotVisual":
                slots |= {slot["m_PathID"]: i for i, slot in enumerate(fields["m_deckRuneSlots"], 1)}
    for node in _all(tree):
        for name, fields in node["scripts"]:
            if name == "Rune":
                number = next((slots[i] for i in node["ids"] if i in slots), None)
                uses[fields["m_runeRenderer"]["m_PathID"]] = f"rune {number}"
    conditions.pop(0, None)
    return conditions, uses


def _all(node):
    yield node
    for below in node["below"]:
        yield from _all(below)


def _refers(reference, node):
    return bool(reference) and not reference["m_FileID"] and reference["m_PathID"] in node["ids"]


def walk(node, conditions, at=NOWHERE, only=(), drawn=False):
    """(thing, matrix, conditions, is it drawn) for everything that a card can have."""
    own = [conditions[i] for i in node["ids"] if i in conditions]
    if not node["active"] and not own:
        return
    only = (*only, *(name for name in dict.fromkeys(own) if name not in only))
    drawn = drawn or bool(own)  # What not every card has can be switched off at first.
    yield node, at, only, drawn or node["drawn"]
    for below in node["below"]:
        yield from walk(below, conditions, times(at, below["at"]), only, drawn)


def frame(tree, actor, materials, classes, marks):
    """A frame from its tree, without the lists' numbers for meshes and textures.

    `materials` has the fields of each material, `classes` all textures that differ by class, and `marks` all icons
    of card sets.
    """
    parts, texts = [], {}
    conditions, uses_by_number = purposes(tree, actor)
    for node, at, only, drawn in walk(tree, conditions):
        for field, name in TEXTS.items():
            if _refers(actor.get(field), node):
                texts[name] = _text(node, at)
        if not node["mesh"] or not drawn:
            continue
        for piece, key in enumerate(node["materials"]):
            material = materials.get(key)
            paint = material and PAINTS.get(material["shader"])
            # Materials that are left over paint the last piece once more.
            back = _refers(actor.get("m_cardMesh"), node) and piece == actor["m_cardBackMatIdx"]
            if not paint or back:
                continue
            slots = {"two": ["_MainTex", "_SecondTex"]}.get(paint, ["_MainTex"])
            textures = [material["textures"].get(slot) for slot in slots]
            uses = [uses_by_number[i] for i in node["ids"] if i in uses_by_number]
            if _refers(actor.get("m_portraitMesh"), node) and piece == actor["m_portraitMatIdx"]:
                uses.append("art")
            elif textures[0] and textures[0][0] in classes:
                uses.append("class")
            if len(textures) > 1 and textures[1][0] in marks:
                uses.append("mark")
            if _refers(actor.get("m_cardMesh"), node) and piece == actor["m_premiumRibbon"]:
                uses.append("class color")
            if _refers(actor.get("m_rarityGemMesh"), node):
                uses.append("gem")
            colors = [material["colors"].get(name) for name in COLORS[paint]]
            part = {"mesh": node["mesh"], "piece": piece, "at": rounded(at), "paint": paint}
            part["textures"] = [[t[0], *rounded((*t[1], *t[2]))] if t else None for t in textures]
            part["colors"] = [rounded(c) for c in colors]
            if paint == "two":  # The strength goes with the second color's alpha.
                part["colors"][1][3] = min(part["colors"][1][3] * material["floats"].get("_BlendIntensity", 1), 1)
            if only:
                part["only"] = list(only)
            if uses:
                part["use"] = uses
            if "class" in uses:
                part["split"] = round(material["floats"].get("_MiddleValue", 0.5), 5)
            parts.append((paint in SEE_THROUGH, at[7], part))
    parts.sort(key=lambda part: part[:2])
    return {"parts": [part for *_, part in parts], "texts": texts}


SEE_THROUGH = {"shadow", "stain", "clear"}
COLORS = {
    "plain": ["_Color"],
    "bare": [],
    "two": ["_Color", "_SecondTint"],
    "tint": ["_Color"],
    "gem": ["_tint"],
    "shadow": ["_Color"],
    "stain": ["_Color"],
    "clear": ["_Color"],
}


def _text(node, at):
    fields = next(fields for name, fields in node["scripts"] if name == "UberText")
    size = fields["m_FontSize"] * fields["m_CharacterSize"] * LETTER

    def color(name):
        return rounded(fields[name].values())

    text = {
        "at": rounded(at),
        "width": fields["m_Width"],
        "height": fields["m_Height"],
        "size": size,
        "font": fields["font"],
        "color": color("m_TextColor"),
        "lines": fields["m_LineSpacing"],
        "bold": fields["m_BoldSize"],
    }
    if fields["m_ResizeToFit"]:
        text["smallest"] = fields["m_MinFontSize"] * fields["m_CharacterSize"] * LETTER
    if fields["m_ResizeToFitAndGrow"]:
        text["grows"] = True
    if fields["m_WordWrap"]:
        text["wraps"] = True
    if fields["m_Outline"]:
        text["outline"] = [fields["m_OutlineSize"], color("m_OutlineColor")]
    if fields["m_Underwear"]:
        text["cut"] = [fields["m_UnderwearWidth"], fields["m_UnderwearHeight"], bool(fields["m_UnderwearFlip"])]
    return {k: rounded([v])[0] if isinstance(v, float) else v for k, v in text.items()}
