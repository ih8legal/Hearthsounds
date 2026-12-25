"""Reads how the game draws a card's golden or signature art, which moves.

The game keeps this in two files for each version of a card: a "material", with a picture, a mask and up to
five layers to paint over it, and usually an "animation", with how the material's numbers change. This turns
them into a "look", with only what the app needs:

    {"main": 0, "mask": 1, "layers": [...]}     newer cards: layers that are painted one after the other
    {"main": 0, "mask": 1, "effects": [...]}    older cards: effects that are added up first
    {"main": 0}                                 a picture that stands still

Textures are numbers in a list, see game_art.py. The app's CardLook.kt and LookShader.kt say what each number
does. A number that changes is a list with a letter in front, and time is in seconds:

    ["r", start, speed]                             rises
    ["c", time, value, slope in, slope out, ...]    follows a curve through these points, again and again
    ["n", speed, lowest, highest, seed]             wanders at random
"""

import math

# The game's programs that draw a card's art. The few cards with another one only get their normal art.
LAYERED, EFFECTS, STILL = "Uber/UberGoldenCard", "Custom/Card/GoldenPortraitUber", "Custom/Card/Unlit_Portrait"
STEP = 1e9  # the slope of a curve that jumps

# What a layer has: our name, the game's, and what it is if the file doesn't say.
LAYER = {
    "color": ("Color", (1, 1, 1, 1)),
    "mask": ("Mask", None),
    "move": ("Translate", (0, 0, 0, 0)),
    "turn": ("Rotate", (0, 0, 0.5, 0.5)),
    "size": ("Scale", (1, 1, 0.5, 0.5)),
    "blend": ("Blend", (0, 0, 0, 0)),
    "push": ("Distortion", (0, 0, 0, 0)),
}
FLOW = {
    "flowMove": ("FlowTranslate", (0, 0, 0, 0)),
    "flowTurn": ("FlowRotate", (0, 0, 0.5, 0.5)),
    "flowSize": ("FlowScale", (1, 1, 0.5, 0.5)),
}
MASKS = {1: (1, 0, 0, 0), 2: (0, 1, 0, 0)}


def short(x):
    """A number with as many digits as the eye could need."""
    x = float(f"{x:.4g}")
    return int(x) if x == int(x) and abs(x) < 1e6 else x


def curve(settings):
    """A curve of the game with its speed, scale and offset worked in, or a plain number if it never changes."""
    speed, scale, offset = settings["speed"], settings["scale"], settings["offset"]
    keys = [
        (k["time"], k["value"] * scale + offset, k["inSlope"] * scale, k["outSlope"] * scale)
        for k in settings["animationCurve"]["m_Curve"]
    ]
    if not keys:
        return offset
    if len(keys) == 1 or not speed or all(value == keys[0][1] and not any(slopes) for _, value, *slopes in keys):
        return keys[0][1]
    if speed < 0:  # backwards
        keys = [(-time, value, -after, -before) for time, value, before, after in reversed(keys)]
    speed = abs(speed)
    out = ["c"]
    for time, value, *slopes in keys:
        out += [short(time / speed), short(value)]
        out += [short(slope * speed) if math.isfinite(slope) else STEP for slope in slopes]
    return out


def moving(element):
    """How one number changes, or None if it doesn't."""
    if element["animationCurve"]["enabled"]:
        return curve(element["animationCurve"])
    chance = element["randomAnimation"]
    if chance["enabled"]:
        strength = [k["value"] for k in chance["intensityCurve"]["m_Curve"]]
        scale = chance["scale"] * (sum(strength) / len(strength) if strength else 1)
        ends = [short(chance[end] * scale) for end in ("minValue", "maxValue")]
        return ["n", short(chance["speed"]), *ends, short(chance["seed"])]
    if element["incrementingValue"]:
        speed, start = element["incrementingSpeed"], element["incrementingLastValue"]
        return ["r", 0, short(speed)] if speed else start
    return None


class Material:
    """A material's numbers, with how they change. `shader` is the name of the program that draws it."""

    def __init__(self, tree, animation, shader):
        saved = tree["m_SavedProperties"]
        textures = dict(saved["m_TexEnvs"])
        self.shader = shader
        self.keywords = set(tree.get("m_ValidKeywords") or [])
        self.numbers = dict(saved["m_Floats"])
        self.vectors = {name: [v["r"], v["g"], v["b"], v["a"]] for name, v in saved["m_Colors"]}
        self.textures = {k: (t["m_Texture"]["m_FileID"], t["m_Texture"]["m_PathID"]) for k, t in textures.items()}
        self.area = [1, 1, 0, 0]  # the part of the picture to show: its size, then where it starts
        if "_MainTex" in textures:
            size, start = textures["_MainTex"]["m_Scale"], textures["_MainTex"]["m_Offset"]
            self.area = [size["x"], size["y"], start["x"], start["y"]]
        for change in (animation or {}).get("animations", []):
            vector = self.vectors.get(change["materialPropertyName"])
            if not vector or change["propertyType"] != 1:
                continue  # a few change a color, which hardly shows
            for element in change["animationElement"]:
                new = moving(element)
                if new is not None:
                    vector[element["element"]] = new

    def vector(self, name, default):
        return [x if isinstance(x, list) else short(x) for x in self.vectors.get(name, default)]


def look(material, texture, main):
    """The look of a material. `texture` gives a texture its number, or None if the game doesn't have it. `main` is
    for materials that leave the picture itself to the card."""
    given = texture(material.textures.get("_MainTex"))
    out = {"main": texture(main) if given is None else given}
    if out["main"] is None:
        return None
    if material.area != [1, 1, 0, 0]:
        out["area"] = [short(x) for x in material.area]
    if material.shader not in (LAYERED, EFFECTS):
        return out if material.shader == STILL else None
    mask = texture(material.textures.get("_MaskTex"))
    if mask is not None:
        out["mask"] = mask
    if material.shader == LAYERED:
        out["layers"] = _layers(material, texture)
    else:
        out |= _effects(material, texture)
    return out


def _layers(m, texture):
    count = 5 if "_LAYER5" in m.keywords else 4 if "_LAYER4" in m.keywords else 3
    inherit = m.vectors.get("_Layers_Inherit_Transform", [0] * 4)
    layers = []
    for i in range(1, count + 1):
        prefix = f"_Layer{i}_"
        layer = {}
        fields = dict(LAYER)
        flows = {f"_LAYER{i}_FLOWMAP", f"_LAYER{i}_FLOWMAP_ROTATION"} & m.keywords
        if flows:
            fields |= FLOW
            if f"_LAYER{i}_FLOWMAP_ROTATION" not in flows:
                del fields["flowTurn"]
        for ours, (theirs, default) in fields.items():
            value = m.vector(prefix + theirs, default or MASKS.get(i, (0, 0, 1, 0)))
            if value != [*(default or ())]:
                layer[ours] = value
        if i > 1 and inherit[i - 2]:
            layer["inherit"] = short(inherit[i - 2])
        shows = any(layer["mask"]) and (any(layer.get("blend", ())) or any(layer.get("push", ())))
        picture = texture(m.textures.get(prefix + "Tex")) if shows else None
        flow = texture(m.textures.get(prefix + "FlowTex")) if flows and picture is not None else None
        if picture is not None and (flow is not None or not flows):
            layer["texture"] = picture
            if flows:
                layer["flow"] = flow
        else:
            # Nothing to see, but the next layer may move along with this one.
            layer = {k: layer[k] for k in ("move", "turn", "size", "inherit") if k in layer}
        layers.append(layer)
    while layers and "texture" not in layers[-1]:
        layers.pop()
    return layers


class Effect:
    """The settings of one effect of an older card."""

    def __init__(self, material, number):
        self._material, self._prefix = material, f"_Fx{number}_"

    def __call__(self, name, default=0):
        return self._material.numbers.get(self._prefix + name, default)

    def two(self, name, default=0):
        return [short(self(name + "X", default)), short(self(name + "Y", default))]

    def vector(self, name, default):
        return self._material.vectors.get(self._prefix + name, default)

    def texture(self, name):
        return self._material.textures.get(self._prefix + name)


def _effects(m, texture):
    alpha = "FX3_ALPHABLEND" in m.keywords
    count = 4 if "LAYER4" in m.keywords else 3
    out = {"effects": [_effect(m, i, texture, covers=i == 4 or (i == 3 and alpha)) for i in range(1, count + 1)]}
    if alpha:
        out["covers"] = 1
    mix = [m.numbers.get("_Fx2_Blend", 0), m.numbers.get("_Fx3_Blend", 0)]
    glow = m.numbers.get("_FxBrightness", 0) * m.numbers.get("_FxIntensity", 1)
    warp = m.vectors.get("_DistortionVector", [1, 1])[:2]
    if any(mix):
        out["mix"] = [short(x) for x in mix]
    if glow:
        out["glow"] = short(glow)
    if warp != [1, 1]:
        out["warp"] = [short(x) for x in warp]
    if m.numbers.get("_Fx4_AddAlpha", 1) < 0.5:
        out["adds"] = 1
    return out


def _effect(m, i, texture, covers):
    """An effect either adds light or `covers` the picture. An empty one means there is nothing to see."""
    get = Effect(m, i)
    pace = m.numbers.get("_TimeScale", 1) / 20  # the game counts in units of 20 seconds here
    r, g, b, a = get.vector("Color", [1, 1, 1, 1])
    power = get("Intensity", 1)
    if covers:
        gain, strength = get("ColorIntensity", 1), power if i == 4 and get("AddAlpha", 1) < 0.5 else a * power
    else:
        gain, strength = a * power, 0
    out = {"color": [short(r * gain), short(g * gain), short(b * gain), short(strength)], "size": get.two("Scale", 1)}
    push = get("Distortion") if i < 4 else 0
    shows = strength if covers else any(out["color"][:3])
    picture = texture(get.texture("Tex")) if shows or push else None
    if picture is None:
        return {}
    out["texture"] = picture
    if push:
        out["push"] = short(push)
    if i < 4 and get("Invert"):
        out["invert"] = short(get("Invert"))

    how = get("ScrollRotateFlow") if i == 1 else get("ScrollRotate") if i < 4 else 0
    turns = False
    if how > 1 if i == 1 else i == 3 and "FX3_FLOWMAP" in m.keywords:
        out["flow"] = texture(get.texture("FlowMap"))
        if out["flow"] is None:
            return {}
        out["flowAt"] = [short(get("FlowAngle")), *get.two("FlowOffset"), *get.two("FlowScale", 1)]
        out["scroll"] = [0, short(get("FlowScrollX") * pace), short(get("FlowScrollY") * pace)]
    elif how > 0:
        turns = True
        center = [short(get("RotationX", 0.5) + 0.5), short(get("RotationY", 0.5) + 0.5)]
        out["turn"] = [short(get("RotSpeed", 10) * pace), *center]
    else:
        out["scroll"] = [short(get("ScrollAngle")), short(get("ScrollX") * pace), short(get("ScrollY") * pace)]
    sway = get.vector("Oscillation", [1, 1, 0, 0])
    if get("OscillationSpeed") or any(sway[2:]):
        out["sway"] = [short(get("OscillationSpeed") * pace), *map(short, sway)]
    if get("PusleAmount"):
        clip = -get("PusleClip") if turns and i > 1 else get("PusleClip")
        speed = get("PusleRate", 20) * pace
        out["pulse"] = [short(get("PusleAmount")), short(speed), short(get("PusleIntensity", 1)), short(clip)]
    return out
