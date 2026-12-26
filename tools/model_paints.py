"""Turns the materials of diamond cards' models, and of everything else that is painted live, into paints that the app
can mix.

The game has a lot of paint programs for these, but they are all put together from the same few steps. A paint only has
the ones that show. The app does them in this order:

- main: a texture. See below for how it is placed.
- push: a texture that moves the main one's place about, by (red, green) - 0.5, times "by".
- effect: another texture that is painted over the main one, and pushes it too. See below.
- fade: [height, share]. The texture has two pictures of this height, one above the other. The share is of the upper
  one.
- with: a second texture whose colors are added to the main one ("adds"), or that it is multiplied with, or that moves
  its place about like push does ("by": [right, up]). If it "fades", only the alphas are multiplied.
- ramp: three colors one after the other, for dark, for the place "at", and for light. The main texture's red says
  which.
- color: what all of that is multiplied with.
- rim: {color, alpha, width} or {color, front, power} for the edges of a mesh, where it turns away from us. With "width"
  the color and alpha are added there, on so much of what can be seen of it. With "front", everything is multiplied with
  a color that goes from that one to this one at the edges: with (1 - how much it faces us) to that power. If it "adds",
  as much of that color is added as its alpha says, instead.
- points: the mesh's points have colors. Multiply with those too.
- glow: a texture with light that is added, as much as the alpha says that is there so far.
- mask: multiply with this texture's red, or with everything it has if "whole". If it "fades", only the alpha counts.
- dissolve: [start, width] of what the alpha has to be to be seen, and whether the second texture's alpha counts.
- window: only what is in the middle of it can be seen. "part" is how wide and high it is on the mesh's texture places,
  and how far to the right and up. It is {part}(place) = p, and then "by" times 16 * p.x * (1 - p.x) * p.y * (1 - p.y).
  "corners" is how much can be seen in each corner of the mesh, if that isn't all.
- sinks: [height, distance] over which it fades where it comes close to the board.
- light: this much is added to the colors.
- ready: multiply the colors with the alpha now, because the way of blending doesn't.
- mixed: the same, but the texture's colors have its own alpha in them already. So only the other alphas count.
- darkens: how much it darkens what is behind it: from white for no alpha to the color for all of it.
- bright: that hides as much of what is behind it as its brightest color says, whatever the texture's alpha is.
- shades: that is painted on something see-through, so the alpha has to say how much darker it gets.
- shines: the same for light that hides as much of what is behind it as it shines.
- even: how much can be seen through it is only up to the color's alpha, and the same everywhere. The main texture's
  alpha has another purpose then, such as where the effect shows.
- solid: nothing can be seen through it, whatever the alpha says.

A texture is {"texture": which, "part": [width, height, right, up]}, and maybe with

- second: it is placed by the points' second place on textures
- swap: right and up are swapped after that
- turn: [angle, angle for each second], around its middle
- roll: how far it moves in a second
- kind: 1 if red is the alpha too, 2 if the alpha is everything, 3 if its brightness is everything, and 4 if the
  brightest of its colors is the alpha
- clamps: it isn't repeated. Its edge goes on instead.
- free: only for "glow". It is added everywhere, and not only where something is.
- global: it lies on the board, and doesn't move with the thing. "part" is for places on the board then.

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
DISSOLVES = "dissolve", "dissolvesWithSecond"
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
        """A texture and where it is, or None if there is none. `more` only counts where it isn't False."""
        found = self._material["textures"].get(slot)
        if not found:
            return None
        which, size, offset = found
        width, height, right, up = self._changed(slot + "_ST", [*size, *offset])
        part = [width * scale[0], height * scale[1], right * scale[0], up * scale[1]]
        more = {name: value for name, value in more.items() if value is not False}
        return {"texture": which, "part": part, "roll": [r * PACE for r in roll]} | more

    def is_nothing(self, slot):
        return self._material["empty"].get(slot, "white") in NOTHING


def times(color, strength):
    return [c * strength for c in color]


def is_known(shader):
    return shader in SHADERS or shader in GOLDEN or shader == CUTS


def paint(material, now, is_clear=False, ambient=None):
    """A material's paint at one moment, or None if it can't be seen at all.

    `is_clear` is whether something behind it can be seen. It only matters for programs that aren't known. `ambient` is
    the color of the light around it, which only some materials ask for."""
    stuff = Stuff(material, now)
    shader = stuff.shader
    if shader == CUTS:
        return {"cuts": True}
    if shader in GOLDEN:
        return _golden(material, now)
    made = SHADERS.get(shader, _clear if is_clear else _plain)(stuff)
    if shader in COLORED:
        made["points"] = True
    if ambient and stuff.on("_LightingBlend"):
        made["color"] = [own * light for own, light in zip(made.get("color", WHITE), [*ambient, 1])]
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


def _bare_and_clear(stuff):
    return {"main": stuff.texture("_MainTex")}


def _ready(stuff):
    return {"main": stuff.texture("_MainTex"), "ready": True}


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


def _tinted(stuff):
    """Unity's own programs for things that shine, and what was made from them, count half a color as all of it."""
    tint = times(stuff.vector("_TintColor", [0.5] * 4), 2)
    own = stuff.vector("_Color") if stuff.shader.startswith("Hero/") else WHITE
    color = [a * b for a, b in zip(tint, own)]
    strong = [*times(color[:3], stuff.number("_Intensity", 1)), color[3] * stuff.number("_Alpha", 1)]
    return {"main": stuff.texture("_MainTex"), "color": strong}


def _as_alpha(stuff):
    tint = times(stuff.vector("_TintColor", [0.5] * 4), 2)
    strong = [*times(tint[:3], stuff.number("_Intensity", 1)), tint[3] * stuff.number("_AlphaIntensity", 1)]
    return {"main": stuff.texture("_MainTex", kind=4), "color": strong}


def _stronger(stuff):
    color = stuff.vector("_Color")
    return {"main": stuff.texture("_MainTex"), "color": [*times(color[:3], stuff.number("_ColorMul", 2)), color[3]]}


def _strong_darkening(stuff):
    color = stuff.vector("_Color")
    return {
        "main": stuff.texture("_MainTex"),
        "color": [*times(color[:3], stuff.number("_Intensity", 1)), color[3]],
        "darkens": True,
    }


def _darkening_down_to(stuff):
    """This is for shadows on something white. Its color says how dark they can get."""
    least = sum(stuff.vector("_Color")[:3]) / 3
    return {
        "main": stuff.texture("_MainTex"),
        "color": [*[1 - least] * 3, 1],
        "light": [least],
        "ready": True,
        "darkens": True,
    }


def _add_and_multiply(stuff, roll=(0, 0), scale=(1, 1), **steps):
    """These cover what is behind them as much as they shine. Animations make them black when they aren't to be seen."""
    color = stuff.vector("_Color")
    strong = [*times(color[:3], stuff.number("_Intensity", 1)), color[3] * stuff.number("_Alpha", 1)]
    main = stuff.texture("_MainTex", roll, scale)
    return _with({"main": main, "color": strong, "mixed": True, "bright": True}, **steps)


def _add_and_multiply_pushed(stuff):
    push = stuff.texture("_FxTex", stuff.two("_FxScroll"), stuff.two("_FxScale", 1))
    if push:
        push["by"] = [stuff.number("_FxIntensity", 1) * 0.01]
    mask = stuff.texture("_MaskTex", stuff.two("_MaskScroll"), stuff.two("_MaskScale", 1), whole=True)
    return _add_and_multiply(stuff, stuff.two("_Scroll"), stuff.two("_Scale", 1), push=push, mask=mask)


def _add_and_multiply_dissolving(stuff):
    found = _dissolving(stuff)
    return _add_and_multiply(stuff) | {name: found[name] for name in ("with", *DISSOLVES) if name in found}


def _add_and_multiply_with(
    stuff, roll=(0, 0), slot="_FxTex", strength="_FxIntensity", scale=("_ScaleX", "_ScaleY"), **more
):
    """The second texture moves over the first one, and only shows where that is."""
    second = stuff.texture(slot, roll, [stuff.number(name, 1) for name in scale], **more)
    if second:
        second["color"] = [*[stuff.number(strength, 1)] * 3, 1]
    return _add_and_multiply(stuff) | ({"with": second} if second else {})


def _add_and_multiply_scrolling(stuff):
    return _add_and_multiply_with(stuff, stuff.two("_Scroll"))


def _add_and_multiply_placed(stuff):
    """Here nothing moves by itself. An animation can change where the second texture is."""
    out = _add_and_multiply_with(stuff)
    if "with" in out:
        width, height, right, up = out["with"]["part"]
        out["with"]["part"] = [width, height, right + stuff.number("_ScrollX"), up + stuff.number("_ScrollY")]
    return out


def _add_and_multiply_on_board(stuff):
    return _add_and_multiply_with(stuff, stuff.two("_Scroll"), **{"global": True})


def _add_and_multiply_turning(stuff):
    return _add_and_multiply_with(stuff, turn=[0, stuff.number("_RotSpeed") * PACE])


def _add_and_multiply_twice(stuff):
    move = [stuff.number("_Scroll1X"), stuff.number("_Scroll1Y")]
    return _add_and_multiply_with(stuff, move, "_FxTex1", "_FxIntensity1", ("_Scale1X", "_Scale1Y"))


def _clear_and_adding(stuff):
    main, color = stuff.texture("_MainTex"), stuff.vector("_Color")
    glow = stuff.texture("_AddTex", free=True)
    if glow:
        glow["color"] = times(stuff.vector("_AddColor")[:3], stuff.number("_AdditiveIntensity", 1))
    strong = [*color[:3], color[3] * stuff.number("_TransparentIntensity", 1)]
    return _with({"main": main, "color": strong, "ready": True}, glow=glow)


def _dissolving(stuff, slot="_DissolveTex", amount="_Dissolve"):
    """Parts of it go away one after the other. A second texture says when."""
    second = stuff.texture(slot, kind=1)
    out = {"main": stuff.texture("_MainTex"), "color": stuff.vector("_Color")}
    if second:
        soft = 1 / max(stuff.number("_Cutout", 10), 1)
        gone = stuff.number(amount) * (1 + soft) - soft
        out |= {"with": second | {"by": [0, 0]}, "dissolve": [gone, soft], "dissolvesWithSecond": True}
    return out


def _adding_with_noise(stuff):
    noise = stuff.texture(
        "_AlphaNoise", [stuff.number("_USpeed"), stuff.number("_VSpeed")], [stuff.number("_Scale", 1)] * 2
    )
    color = stuff.vector("_Color")
    out = {"main": stuff.texture("_MainTex"), "color": [*color[:3], color[3] * stuff.number("_AlphaIntensity", 1)]}
    return _with(out, **{"with": noise and noise | {"kind": 3}})


def _rim(stuff, strength=1):
    """More of a color where a mesh turns away from us."""
    found = stuff.vector("_FresnelColor")
    color = times(found[:3], stuff.number("_FresnelIntensity", 1) * strength)
    return {"color": color, "width": [stuff.number("_FresnelWidth", 1)]}


def _clear_with_rim(stuff):
    return _colored(stuff) | {"rim": _rim(stuff) | {"alpha": [stuff.number("_FresnelIntensity", 1)]}}


def _solid_with_rim(stuff):
    return _plain(stuff) | {"rim": _rim(stuff)}


def _scrolling_with_rim(stuff):
    speed = [stuff.number("_UScroll"), stuff.number("_VScroll")]
    return {
        "main": stuff.texture("_MainTex", speed),
        "color": _strong(stuff),
        "rim": _rim(stuff, stuff.number("_Intensity", 1)) | {"alpha": [stuff.number("_FresnelAlpha", 0)]},
    }


def _own_blending(stuff):
    """Unity's program for particles, whose materials say how they are blended."""
    slot = "_BaseMap" if stuff.texture("_BaseMap") else "_MainTex"
    color = stuff.vector("_BaseColor" if slot == "_BaseMap" else "_Color")
    return {"main": stuff.texture(slot), "color": color}


def _lit(stuff):
    """Unity's usual programs. Without a texture, these are only there for whoever made the scene."""
    return _own_blending(stuff) | {"solid": True}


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


def _from_least_alpha(least, start, width):
    """Where a thing dissolves if its alpha goes from `least` to 1 instead of from 0 to 1. With 1 or more, all of it is
    there."""
    return [(start - least) / (1 - least), width / (1 - least)] if least < 0.999 else [-1, 0.001]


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
        "_MainTex",
        times(speed[:2], 1 / PACE),
        kind=pick("TextureType", kinds),
        swap=stuff.on("_SwapUV"),
        clamps=stuff.on("_ClampUV"),
        second=stuff.on("_UVSet") or "_USE_UV1" in stuff.keywords,
    )
    out = {"main": main, "color": [*times(color[:3], strength), color[3] * stuff.number("_AlphaMul", 1)], "ready": True}
    how = pick("SecondTexture", ("NONE", "NOISEUV", "ADD", "MASK", "REFLECTION", "FLOWMAP"))
    if how in (1, 2, 3):
        move = stuff.vector("_SecondTexSpeed_NoiseForce", [0] * 4)
        turn = [stuff.number("_SecondTexInitRot"), stuff.number("_SecondTexRotSpeed")]
        second = stuff.texture(
            "_SecondTex",
            times(move[:2], 1 / PACE),
            kind=pick("SecondTextureType", kinds) if how > 1 else 0,
            swap=stuff.on("_SecondTexSwapUV"),
            clamps=stuff.on("_SecondTexClampUV"),
            second=stuff.on("_SecondUVSet") or "_USE_SECOND_UV1" in stuff.keywords,
            turn=turn if stuff.on("_SecondTexRotation") else [0, 0],
        )
        if second and how == 1:
            out["with"] = second | {"by": move[2:]}
        elif second and how == 2:
            own = stuff.vector("_Color2")
            out["with"] = second | {"color": [*times(own[:3], stuff.number("_ColorMul2", 1)), own[3]], "adds": True}
        elif second:
            # A mask has a color too, but it is black for most of them, and they still show the main texture's colors.
            out["with"] = second | {"fades": True}
    if pick("Coloring", ("NONE", "RAMP", "LOOKUP")) == 1:
        colors = [stuff.vector(name)[:3] for name in ("_LastColor", "_MidColor", "_WhiteColor")]
        out["ramp"] = {
            "dark": colors[0],
            "middle": colors[1],
            "light": colors[2],
            "at": [stuff.number("_MiddlePointPos")],
        }
    if "ramp" not in out and stuff.on("_PremultipliedRGBTexture"):
        del out["ready"]
        out["mixed"] = True
    if "with" in out and (stuff.on("_SecondTexGlobalUV") or "_SECONDTEXGLOBALUV_ON" in stuff.keywords):
        out["with"]["global"] = True
    if stuff.on("_Fresnel") or "_FRESNEL_ON" in stuff.keywords:
        front, border = (stuff.vector(f"_Fresnel{side}Color") for side in ("Front", "Border"))
        front, border = (
            [*times(c[:3], stuff.number(f"_Fresnel{side}ColorMultiplier", 1)), c[3]]
            for c, side in ((front, "Front"), (border, "Border"))
        )
        out["rim"] = {"color": border, "front": front, "power": [stuff.number("_FresnelPower", 1)]}
        if stuff.on("_FresnelBlend"):
            out["rim"]["adds"] = True
    if stuff.on("_VertexMask") or "_VERTEXMASK_ON" in stuff.keywords:
        out["window"] = {
            "part": stuff.vector("_VertexMaskUVScaleOffset", [1, 1, 0, 0]),
            "by": [stuff.number("_VertexMaskAlphaMul", 1)],
            "corners": stuff.vector("_VertexMaskLinearGradient"),
        }
    if stuff.on("_DistanceFadeout") or "_DISTANCEFADEOUT_ON" in stuff.keywords:
        out["sinks"] = [stuff.number("_FadeoutY", -0.06), stuff.number("_FadeoutDistance", 0.3)]
    fades = pick("Dissolve", ("NONE", "MAINALPHA", "SECONDALPHA"))
    if fades in (1, 2):
        out["dissolve"] = _from_least_alpha(
            stuff.number("_MinAlpha"), stuff.number("_DissolveFactor"), stuff.number("_DissolveSmoothness") + 0.001
        )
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
    "Hero/Additive/Additive": _tinted,
    "Hero/Unlit/Unlit_TransparentColor": _colored,
    "Hero/Unlit/Unlit_Texture": _bare,
    "FX/CommonFX": _common,
    # These are only in the entrances of minions.
    "FX/CommonFX (Multiple UVs)": _common,
    "FX/DissolveFX": _common,
    "Hero/Particle/Particles_Transparent": _tinted,
    "Hero/Particle/Particles_Transparent_ColorAsAlpha": _as_alpha,
    "Hero/Particle/Particle Additive": _colored,
    "Hero/Particle/Particle Additive + 1": _stronger,
    "Hero/Particle/Particle Additive Power": _clear,
    "Hero/Particle/Particle Additive Rotate UV": _colored,
    "Hero/Additive/AdditivePower": _clear,
    "Hero/Additive/AdditiveFresnelScrollInverse": _scrolling_with_rim,
    "Hero/AddMultiply/AddMultiply": _add_and_multiply,
    "Hero/Particle/Particle_AddMultiply": _add_and_multiply,
    "Hero/AddMultiply/AddMultiplyDistortion": _add_and_multiply_pushed,
    "Hero/AddMultiply/AddMultiplyDistortion2Layer": _add_and_multiply_pushed,
    "Hero/AddMultiply/AddMultiplyFXScrolling": _add_and_multiply_scrolling,
    "Hero/AddMultiply/AddMultiplyFXScrollingManual": _add_and_multiply_placed,
    "Hero/AddMultiply/AddMultiplyFXWorld": _add_and_multiply_on_board,
    "Hero/AddMultiply/AddMultiplyFXRotation": _add_and_multiply_turning,
    "Hero/AddMultiply/AddMultiplyFXScrolling2Layer": _add_and_multiply_twice,
    "Hero/Particle/Particle_TransparentAdditive": _clear_and_adding,
    "Hero/Particle/Particle Multiply": _strong_darkening,
    "Hero/Multiply/Multiply_AlphaFade": _strong_darkening,
    "Hero/Multiply/Multiply": _darkening_down_to,
    "Hero/ColorMultiply": _strong_darkening,
    "Hero/Unlit_Transparent": _bare_and_clear,
    "Hero/Unlit/Unlit_Transparent": _colored,
    "Hero/Unlit/Unlit_Cutout": _colored,
    "Hero/Unlit/Unlit_Transparent_Fresnel": _clear_with_rim,
    "Hero/Unlit/Unlit_Fresnel": _solid_with_rim,
    "Hero/Unlit/Unlit_TextureColor": _plain,
    "Hero/Unlit/Unlit_Dissolve_GlowEdge": _dissolving,
    "Hero/Transparent_Dissolve": _dissolving,
    "Hero/Diffuse/Diffuse": _bare,
    "Hero/Diffuse/DiffuseColor": _plain,
    "Hero/Diffuse/Diffuse_Transparent": _colored,
    "Hero/Self-Illumin_Diffuse": _plain,
    "Hero/Self-Illumin_DiffuseTransparent": _colored,
    "Effects/AddMul": _add_and_multiply,
    "Effects/AddMulDissolveSingleTex": _add_and_multiply,
    "Effects/AddMulDissolve": _add_and_multiply_dissolving,
    "Hero/Particle/Particle_AddMultiply_Cull": _add_and_multiply,
    "Hero/Particle/FX Particle Additive Alpha 2Layer": _adding_with_noise,
    "Hero/Particle/Particle Additive Twinkle": _colored,
    "Hero/Particle/Particle_TransparentAdditiveScroll": _clear_and_adding,
    "Hero/Particle/Particle_TransparentCutoutDissolve": _tinted,
    "Hero/Particle/Particle_AddCutoutDissolve": _tinted,
    "Hero/Additive/AdditiveFresnelScroll": _scrolling_with_rim,
    "Hero/Unlit/Unlit_Transparent_2sided": _bare_and_clear,
    "Hero/Unlit/Unlit_Dissolve_Simple": _dissolving,
    "Hero/Unlit/Unlit_Dissolve": _dissolving,
    "Hero/Unlit/Unlit_Dissolve_Edge": _dissolving,
    "Hero/Unlit/Unlit_Texture_Desaturate": _bare,
    "Hero/Diffuse/DiffuseReflection": _bare,
    "Hero/Simple Lit": _lit,
    "Universal Render Pipeline/Lit": _lit,
    "Standard": _lit,
    "Custom/Card/Unlit_2Texture2uv": _bare,
    "Custom/FX/FX_SneakySmoke": _clear,
    "Custom/BlendShape/Additive": _clear,
    "Legacy Shaders/Particles/Multiply (Double)": _darkening,
    "Effects/DiffuseEmissive": _plain,
    "Custom/Card/UnlitTexture": _bare,
    "Custom/Card/UnlitTextureReflection": _bare,
    "Custom/Card/UnlitTextureTint": _bare,
    "Custom/Card/Unlit_Portrait": _bare,
    "Custom/Card/Unlit_Desaturate_2Texture2uv": _bare,
    "Custom/Card/SelfIlluminDiffuse": _bare,
    "Custom/HistoryTilePortrait": _bare,
    "Custom/DeckCardBarPortrait": _bare,
    "Legacy Shaders/Particles/Alpha Blended": _tinted,
    "Legacy Shaders/Particles/Alpha Blended Premultiply": _ready,
    "Legacy Shaders/Particles/Additive": _tinted,
    "Legacy Shaders/Particles/Additive (Soft)": _ready,
    "Legacy Shaders/Particles/Multiply": _darkening,
    "Mobile/Particles/Additive": _bare_and_clear,
    "Mobile/Particles/Alpha Blended": _bare_and_clear,
    "Particles/Standard Unlit": _own_blending,
    "Universal Render Pipeline/Particles/Unlit": _own_blending,
}
