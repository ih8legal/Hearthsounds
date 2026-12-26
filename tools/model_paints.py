"""Turns the materials of diamond cards' models into paints that the app can mix.

The game has about thirty paint programs for these models, but they are all put together from the same few steps. A
paint only has the ones that show. The app does them in this order:

- main: a texture. See below for how it is placed.
- push: a texture that moves the main one's place about, by (red, green) - 0.5, times "by".
- effect: another texture that is painted over the main one, and pushes it too. See below.
- fade: [height, share]. The texture has two pictures of this height, one above the other. The share is of the upper one.
- with: a second texture that is added to the main one ("adds"), or that it is multiplied with, or that moves its place
  about like push does ("by": [right, up]).
- ramp: three colors one after the other, for dark, for the place "at", and for light. The main texture's red says where.
- color: what all of that is multiplied with.
- points: the mesh's points have colors. Multiply with those too.
- glow: a texture with light that is added, as much as the alpha says that is there so far.
- mask: multiply with this texture's red, or with everything it has if "whole". If it "fades", only the alpha counts.
- dissolve: [start, width] of what the alpha has to be to be seen, and whether the second texture's alpha counts.
- light: this much is added to the colors.
- ready: multiply the colors with the alpha now, because the way of blending doesn't.
- darkens: how much it darkens what is behind it: from white for no alpha to the color for all of it.
- even: how much can be seen through it is only up to the color's alpha, and the same everywhere. The main texture's
  alpha has another purpose then, such as where the effect shows.
- solid: nothing can be seen through it, whatever the alpha says.

A texture is {"texture": which, "part": [width, height, right, up]}, and maybe with

- second: it is placed by the points' second place on textures
- swap: right and up are swapped before anything else
- turn: [angle, angle for each second], around its middle
- roll: how far it moves in a second
- kind: 1 if red is the alpha too, 2 if the alpha is everything, and 3 if its brightness is everything

An effect has a texture, and these, which come one after the other:

- flow: another texture, whose red and green are the place on the effect's. Its blue says how much of the effect shows.
  "flowSize" is [width, height, middle], and "flowMove" is [right, up, both for each second].
- size: [width, height, middle], turn: [angle, for each second, middle], move: [right, up, both for each second]
- color, and how it is painted: [add, multiply, overlay, cover]
- push: how far it pushes the main texture
- share: how much of it shows is up to "alpha", the main one's, or "mask", the mask's red times "by". Then the mask does
  nothing else.

Some materials are the same as golden art's. They have a "look" instead of all that, see art_looks.py.
"""

from art_looks import EFFECTS, Material, look

PACE = 1 / 20  # the game counts time in units of 20 seconds here
WHITE = [1, 1, 1, 1]
ZERO, ONE, SRC_ALPHA = 0, 1, 5
# What a texture has that a material doesn't name, by the name Unity gives it.
NOTHING = {"black", "clear", ""}
GOLDEN = {EFFECTS, EFFECTS + "Alpha"}
# These use the colors of a mesh's points. The others don't, and there are meshes with colors that make no sense.
COLORED = {
    "Hero/AlphaDistortion/AlphaDistortion",
    "Hero/AlphaDistortion/AlphaDistortion_WithMask",
    "Hero/AlphaDistortion/AlphaDistortion_MaskedDistortion",
    "Hero/Multiply/MultiplyPS",
    "FX/CommonFX",
}
CUTS = "VAT/Depth_Mask"  # Paints nothing, but nothing behind it can be painted after it.


class Stuff:
    """A material's numbers at one moment.

    `material` has its shader's name and defaults, its keywords, numbers, colors and textures, and `now` has what is
    different at this moment."""

    def __init__(self, material, now):
        self._material, self._now = material, now
        self.shader, self.keywords = material["shader"], material["keywords"]

    def number(self, name, default=0):
        for numbers in (self._now, self._material["floats"], self._material["defaults"]):
            if name in numbers and not isinstance(numbers[name], (list, dict)):
                return numbers[name]
        return default

    def vector(self, name, default=WHITE):
        for vectors in (self._material["colors"], self._material["defaults"]):
            if name in vectors and isinstance(vectors[name], list):
                default = vectors[name]
                break
        return self._changed(name, default)

    def _changed(self, name, usual):
        """Numbers that belong together. Sometimes only a few of them are different now."""
        now = self._now.get(name, usual)
        return [now.get(i, x) for i, x in enumerate(usual)] if isinstance(now, dict) else [*now]

    def on(self, name):
        return self.number(name) > 0.5

    def two(self, name, default=0):
        return [self.number(name + "X", default), self.number(name + "Y", default)]

    def texture(self, slot, roll=(0, 0), scale=(1, 1), **more):
        """A texture and where it is, or None if there is none. `more` only counts where it isn't nothing."""
        found = self._material["textures"].get(slot)
        if not found:
            return None
        which, size, offset = found
        width, height, right, up = self._changed(slot + "_ST", [*size, *offset])
        part = [width * scale[0], height * scale[1], right * scale[0], up * scale[1]]
        return {"texture": which, "part": part, "roll": [r * PACE for r in roll]} | more

    def is_nothing(self, slot):
        return self._material["empty"].get(slot, "white") in NOTHING


def times(color, strength):
    return [c * strength for c in color]


def is_known(shader):
    return shader in SHADERS or shader in GOLDEN or shader == CUTS


def paint(material, now):
    """A material's paint at one moment, or None if it can't be seen at all."""
    stuff = Stuff(material, now)
    shader = stuff.shader
    if shader == CUTS:
        return {"cuts": True}
    if shader in GOLDEN:
        return _golden(material, now)
    made = SHADERS.get(shader, _plain)(stuff)
    if shader in COLORED:
        made["points"] = True
    return made if made.get("main") else None


def _golden(material, now):
    """A paint with a look. The colors and numbers in there can change with the timeline too."""
    tree = material["tree"]
    saved = tree["m_SavedProperties"]
    stuff = Stuff(material, now)
    floats = [(name, now.get(name, value)) for name, value in saved["m_Floats"]]
    colors = [(name, dict(zip("rgba", stuff.vector(name)))) for name, _ in saved["m_Colors"]]
    changed = tree | {"m_SavedProperties": saved | {"m_Floats": floats, "m_Colors": colors}}
    found = look(Material(changed, None, EFFECTS), lambda reference: reference and material["follow"](reference), None)
    if not found:
        return None
    main = stuff.texture("_MainTex")
    out = {"look": found, "part": main["part"]}
    if material["shader"] == EFFECTS:
        out["solid"] = True
    return out


def _main(stuff):
    return stuff.texture("_MainTex", stuff.two("_MainTexScroll"), stuff.two("_MainTexScale", 1))


def _mask(stuff, slot="_MaskTexture"):
    second = stuff.on("_MaskUVSource")
    return stuff.texture(slot, stuff.two("_MaskScroll"), stuff.two("_MaskScale", 1), second=second)


def _push(stuff):
    found = stuff.texture("_DistortionTexture", stuff.two("_DistortionScroll"), stuff.two("_DistortionScale", 1))
    return found and found | {"by": [stuff.number("_DistortionIntensity", 1) * 0.01]}


def _strong(stuff):
    return times(stuff.vector("_Color"), stuff.number("_Intensity", 1))


def _with(out, **steps):
    """Adds the steps that there are."""
    return out | {name: step for name, step in steps.items() if step}


def _plain(stuff):
    return {"main": stuff.texture("_MainTex"), "color": [*stuff.vector("_Color")[:3], 1], "solid": True}


def _bare(stuff):
    return {"main": stuff.texture("_MainTex"), "solid": True}


def _colored(stuff):
    return {"main": stuff.texture("_MainTex"), "color": stuff.vector("_Color")}


def _darkening(stuff):
    return _colored(stuff) | {"darkens": True}


def _clear(stuff):
    return {"main": stuff.texture("_MainTex"), "color": _strong(stuff)}


def _fading(stuff):
    return _plain(stuff) | {"fade": [stuff.number("_VAT_UVStart") / 2, stuff.number("_MainTex_Blend")]}


def _scrolling(stuff):
    return {"main": stuff.texture("_MainTex", stuff.two("_Scroll")), "color": _strong(stuff)}


def _masked(stuff):
    return _with({"main": _main(stuff), "color": _strong(stuff)}, mask=_mask(stuff))


def _glowing(stuff):
    angle = stuff.number("_FXRotate")
    glow = stuff.texture(
        "_FXTex",
        stuff.two("_FXScroll"),
        stuff.two("_FXScale", 1),
        second=stuff.on("_FXUVSource"),
        turn=[angle, 0],
    )
    if glow:
        glow["color"] = times(stuff.vector("_FXTint")[:3], stuff.number("_FXIntensity", 1))
    return _with({"main": _main(stuff), "color": stuff.vector("_Color"), "solid": True}, glow=glow)


def _old_glowing(stuff):
    speed = [stuff.number("_XSpeed") / PACE, stuff.number("_YSpeed") / PACE]
    glow = stuff.texture("_ScrollingTex", speed, stuff.two("_Scale", 1))
    if glow:
        glow["color"] = times(stuff.vector("_TintColor")[:3], stuff.number("_Intensity", 1))
    main = stuff.texture("_MainTex")
    return _with({"main": main, "color": [*stuff.vector("_tint")[:3], 1], "solid": True}, glow=glow)


def _pushed(stuff):
    return _with({"main": _main(stuff), "color": _strong(stuff)}, push=_push(stuff))


def _pushed_and_masked(stuff):
    return _with(_pushed(stuff), mask=_mask(stuff))


def _pushed_where_masked(stuff):
    out = _pushed(stuff)
    mask = _mask(stuff)
    if "push" in out and mask:
        out["push"] |= {"mask": mask | {"by": [stuff.number("_MaskIntensity", 1)]}}
    return out


def _old_pushed(stuff):
    """The same as _pushed, with other names."""
    main = stuff.texture("_MainTex", stuff.two("_Scroll"), stuff.two("_Scale", 1))
    push = stuff.texture("_FxTex", stuff.two("_FxScroll"), stuff.two("_FxScale", 1))
    if push:
        push["by"] = [stuff.number("_FxIntensity", 1) * 0.01]
    return _with({"main": main, "color": _strong(stuff)}, push=push)


def _old_pushed_where_masked(stuff):
    out = _old_pushed(stuff)
    mask = _mask(stuff, "_MaskTex")
    if "push" in out and mask:
        out["push"] |= {"mask": mask | {"by": [stuff.number("_MaskIntensity", 1)]}}
    return out


def _two_textures(stuff):
    mask = stuff.texture("_FxTex", stuff.two("_Scroll"), stuff.two("_Scale", 1), whole=True)
    return _with({"main": stuff.texture("_MainTex"), "color": _strong(stuff)}, mask=mask)


def _effect(stuff, **more):
    found = stuff.texture("_EffectTex")
    if not found:
        return None
    turn, move = stuff.vector("_EffectRotate", [0, 0, 0.5, 0.5]), stuff.vector("_EffectTranslate", [0] * 4)
    return found | {
        "size": stuff.vector("_EffectScale", [1, 1, 0.5, 0.5]),
        "turn": turn,
        "move": [*move[:2], *times(move[2:], PACE)],
        "color": stuff.vector("_EffectColor"),
        "how": stuff.vector("_EffectBlend", [0] * 4),
        "push": stuff.vector("_EffectDistort", [0] * 4)[:2],
        **more,
    }


def _with_effect(stuff):
    out = {"main": _main(stuff), "color": _strong(stuff)}
    if stuff.number("_UseAlpha", 1) < 0.5:  # An older version of this program doesn't ask.
        out["even"] = True
    return _with(out, effect=_effect(stuff, share="alpha"))


def _with_masked_effect(stuff):
    mask = _mask(stuff)
    effect = _effect(stuff, share="mask", by=[stuff.number("_MaskIntensity", 1)]) if mask else None
    out = _with_effect(stuff) | {"mask": mask, "effect": effect}
    return {name: step for name, step in out.items() if step is not None}


def _with_flow(stuff):
    flow = stuff.texture("_FlowMapTex")
    move = stuff.vector("_FlowMapTranslate", [0] * 4)
    effect = flow and _effect(
        stuff,
        flow=flow["texture"],
        flowSize=stuff.vector("_FlowMapScale", [1, 1, 0.5, 0.5]),
        flowMove=[*move[:2], *times(move[2:], PACE)],
    )
    return _with({"main": _main(stuff), "color": stuff.vector("_Color")}, effect=effect)


def _solid_with_flow(stuff):
    return _with_flow(stuff) | {"solid": True}


def _common(stuff):
    """The game's newest program, which can do a lot by itself."""

    def pick(name, words):
        """Which one of a list of settings is on. The number only says so if there is no keyword."""
        own = [i for i, word in enumerate(words) if f"_{name.upper()}_{word}" in stuff.keywords]
        return own[0] if own else round(stuff.number(f"_{name}"))

    kinds = ("RGBA", "RGBR", "AAAA", "MAKEBW")
    color, strength = stuff.vector("_Color"), stuff.number("_ColorMul", 1)
    speed = (
        stuff.vector("_ScrollingSpeed", [0] * 4)
        if stuff.on("_Scrolling") or "_SCROLLING_ON" in stuff.keywords
        else [0, 0]
    )
    main = stuff.texture(
        "_MainTex", times(speed[:2], 1 / PACE), kind=pick("TextureType", kinds), swap=stuff.on("_SwapUV")
    )
    out = {"main": main, "color": [*times(color[:3], strength), color[3] * stuff.number("_AlphaMul", 1)], "ready": True}
    how = pick("SecondTexture", ("NONE", "NOISEUV", "ADD", "MASK", "SPLINE", "FLOWMAP"))
    if how in (1, 2, 3):
        move = stuff.vector("_SecondTexSpeed_NoiseForce", [0] * 4)
        turn = [stuff.number("_SecondTexInitRot"), stuff.number("_SecondTexRotSpeed")]
        second = stuff.texture(
            "_SecondTex",
            times(move[:2], 1 / PACE),
            kind=pick("SecondTextureType", kinds) if how > 1 else 0,
            swap=stuff.on("_SecondTexSwapUV"),
            turn=turn if stuff.on("_SecondTexRotation") else [0, 0],
        )
        if second and how == 1:
            out["with"] = second | {"by": move[2:]}
        elif second:
            own = stuff.vector("_Color2")
            second["color"] = [*times(own[:3], stuff.number("_ColorMul2", 1)), own[3]]
            out["with"] = second | ({"adds": True} if how == 2 else {})
    if pick("Coloring", ("NONE", "RAMP", "LOOKUP")) == 1:
        colors = [stuff.vector(name)[:3] for name in ("_LastColor", "_MidColor", "_WhiteColor")]
        out["ramp"] = {
            "dark": colors[0],
            "middle": colors[1],
            "light": colors[2],
            "at": [stuff.number("_MiddlePointPos")],
        }
    fades = pick("Dissolve", ("NONE", "MAINALPHA", "SECONDALPHA"))
    if fades in (1, 2):
        out["dissolve"] = [stuff.number("_DissolveFactor"), stuff.number("_DissolveSmoothness") + 0.001]
        if fades == 2 and "with" in out:
            out["dissolvesWithSecond"] = True
    return out | {"light": [stuff.number("_ColorAdd")]}


SHADERS = {
    "VAT/Unlit_Diffuse": _plain,
    "VAT/Unlit_Diffuse_FadeTexture": _fading,
    "VAT/Unlit_Transparent": _clear,
    "VAT/Simple_Scroll": _scrolling,
    "VAT/Simple_Scroll_Masked": _masked,
    "VAT/Diffuse_Additive_Scroll": _glowing,
    "VAT/Distortion": _pushed,
    "VAT/Distortion_Masked": _pushed_and_masked,
    "VAT/Distortion_MaskedDistortion": _pushed_where_masked,
    "VAT/Diffuse_Effect": _with_effect,
    "VAT/Diffuse_Effect_Masked": _with_masked_effect,
    "VAT/Unlit_Diffuse_Flowmap": _solid_with_flow,
    "VAT/Unlit_Transparent_Flowmap": _with_flow,
    "Hero/Diffuse/DiffuseAlphaMaskScroller": _old_glowing,
    "Hero/AlphaDistortion/AlphaDistortion": _pushed,
    "Hero/AlphaDistortion/AlphaDistortion_WithMask": _pushed_and_masked,
    "Hero/AlphaDistortion/AlphaDistortion_MaskedDistortion": _old_pushed_where_masked,
    "Hero/TransparentDistortion": _old_pushed,
    "Hero/AlphaScroll_2Textures": _two_textures,
    "Hero/Multiply/MultiplyPS": _darkening,
    "Hero/Additive/Additive": _colored,
    "Hero/Unlit/Unlit_TransparentColor": _colored,
    "Hero/Unlit/Unlit_Texture": _bare,
    "FX/CommonFX": _common,
}
