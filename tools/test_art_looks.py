import math
import unittest

import art_looks as a

NEVER = {"animationCurve": {"enabled": 0}, "randomAnimation": {"enabled": 0}, "incrementingValue": 0}


def material(shader, keywords=(), numbers=(), vectors=(), textures=()):
    """A material the way UnityPy reads it. Textures are {name: place}, all in the first file."""
    one, zero = {"x": 1.0, "y": 1.0}, {"x": 0.0, "y": 0.0}
    used = {
        k: {"m_Texture": {"m_FileID": 1, "m_PathID": p}, "m_Scale": one, "m_Offset": zero}
        for k, p in dict(textures).items()
    }
    saved = {
        "m_Floats": list(dict(numbers).items()),
        "m_Colors": [(k, dict(zip("rgba", v))) for k, v in dict(vectors).items()],
        "m_TexEnvs": list(used.items()),
    }
    return {"m_ValidKeywords": list(keywords), "m_SavedProperties": saved}, shader


def look(tree, moves=None, lost=()):
    """The look of a material. The number of a texture is its place in the file."""
    known = {}

    def texture(reference):
        place = reference and reference[1]
        return known.setdefault(place, place) if place and place not in lost else None

    return a.look(a.Material(tree[0], moves, tree[1]), texture, (1, 99))


def curve(*keys, speed=1.0, scale=1.0, offset=0.0):
    keys = [dict(zip(("time", "value", "inSlope", "outSlope"), key)) for key in keys]
    return {"enabled": 1, "animationCurve": {"m_Curve": keys}, "speed": speed, "scale": scale, "offset": offset}


class Numbers(unittest.TestCase):
    def test_few_digits(self):
        self.assertEqual([a.short(x) for x in (0.0599999986, 1.0, -5456.19, 0.0, 1e-7)], [0.06, 1, -5456, 0, 1e-07])

    def test_a_curve_has_its_speed_and_size_worked_in(self):
        wave = curve((0, -1, 0, 2), (1, 1, 2, 0), speed=0.5, scale=3, offset=10)
        self.assertEqual(a.curve(wave), ["c", 0, 7, 0, 3, 2, 13, 3, 0])

    def test_a_curve_that_jumps_or_runs_backwards(self):
        jump = curve((0, 0, 0, math.inf), (1, 5, math.inf, 0))
        self.assertEqual(a.curve(jump), ["c", 0, 0, 0, a.STEP, 1, 5, a.STEP, 0])
        back = curve((0, 1, 0, 2), (4, 3, 6, 0), speed=-2)
        self.assertEqual(a.curve(back), ["c", -2, 3, 0, -12, 0, 1, -4, 0])

    def test_a_curve_that_never_changes_is_a_plain_number(self):
        for still in (
            curve((0, 2, 0, 0)),
            curve((0, 2, 0, 0), (1, 2, 0, 0)),
            curve((0, 2, 1, 1), (1, 3, 1, 1), speed=0),
        ):
            self.assertEqual(a.curve(still | {"scale": 3.0, "offset": 1.0}), 7)
        self.assertEqual(a.curve(curve(offset=4)), 4)

    def test_what_changes_and_how(self):
        self.assertIsNone(a.moving(NEVER))
        rising = NEVER | {"incrementingValue": 1, "incrementingLastValue": 81.5, "incrementingSpeed": 0.06}
        self.assertEqual(a.moving(rising), ["r", 0, 0.06])
        self.assertEqual(a.moving(rising | {"incrementingSpeed": 0.0}), 81.5)
        strength = {"m_Curve": [{"value": 0.0}, {"value": 1.0}]}
        chance = {"enabled": 1, "minValue": 0.0, "maxValue": 1.0, "speed": 0.5, "scale": 4.0, "seed": 3.0}
        self.assertEqual(
            a.moving(NEVER | {"randomAnimation": chance | {"intensityCurve": strength}}), ["n", 0.5, 0, 2, 3]
        )


class Layered(unittest.TestCase):
    def make(self, keywords=(), vectors=(), textures=(), **more):
        main = {"_MainTex": 1, "_MaskTex": 2}
        return look(material(a.LAYERED, keywords, (), vectors, main | dict(textures)), **more)

    def test_a_layer_says_only_what_is_out_of_the_ordinary(self):
        found = self.make(
            vectors={
                "_Layer1_Blend": [0.2, 1, 0, 0.5],
                "_Layer1_Color": [1, 1, 1, 1],
                "_Layer1_Mask": [0, 0, 1, 0],
                "_Layer1_Scale": [2, 2, 0.5, 0.5],
            },
            textures={"_Layer1_Tex": 7},
        )
        layer = {"blend": [0.2, 1, 0, 0.5], "mask": [0, 0, 1, 0], "size": [2, 2, 0.5, 0.5], "texture": 7}
        self.assertEqual(found, {"main": 1, "mask": 2, "layers": [layer]})

    def test_layers_that_do_nothing_are_left_out(self):
        see = [0, 1, 0, 1]
        textures = {"_Layer1_Tex": 7, "_Layer2_Tex": 8, "_Layer3_Tex": 9, "_Layer4_Tex": 10}
        vectors = {"_Layer2_Blend": see, "_Layer3_Blend": see, "_Layer3_Mask": [0, 0, 0, 0], "_Layer4_Blend": see}
        layers = self.make(vectors=vectors, textures=textures)["layers"]  # the fourth isn't switched on
        self.assertEqual(layers, [{}, {"blend": see, "mask": [0, 1, 0, 0], "texture": 8}])
        self.assertEqual(self.make(vectors=vectors, textures=textures, lost=[8])["layers"], [])
        self.assertEqual(len(self.make(["_LAYER4"], vectors, textures)["layers"]), 4)

    def test_a_layer_can_move_along_with_one_that_cannot_be_seen(self):
        vectors = {
            "_Layer1_Rotate": [1, 0, 0.5, 0.5],
            "_Layer2_Blend": [0, 0, 0, 1],
            "_Layers_Inherit_Transform": [1, 0, 0, 0],
        }
        first, second = self.make(vectors=vectors, textures={"_Layer1_Tex": 7, "_Layer2_Tex": 8})["layers"]
        self.assertEqual(first, {"turn": [1, 0, 0.5, 0.5]})
        self.assertEqual(second["inherit"], 1)

    def test_only_a_layer_that_flows_has_a_flow_map(self):
        vectors = {
            "_Layer1_Blend": [1, 0, 0, 0],
            "_Layer1_FlowRotate": [2, 0, 0.5, 0.5],
            "_Layer1_FlowScale": [3, 3, 0.5, 0.5],
        }
        textures = {"_Layer1_Tex": 7, "_Layer1_FlowTex": 8}
        plain, flows, turns = (
            self.make(keywords, vectors, textures)["layers"][0]
            for keywords in ([], ["_LAYER1_FLOWMAP"], ["_LAYER1_FLOWMAP_ROTATION"])
        )
        self.assertFalse({"flow", "flowSize", "flowTurn"} & plain.keys())
        self.assertEqual([flows["flow"], flows["flowSize"], flows.get("flowTurn")], [8, [3, 3, 0.5, 0.5], None])
        self.assertEqual(turns["flowTurn"], [2, 0, 0.5, 0.5])
        self.assertEqual(self.make(["_LAYER1_FLOWMAP"], vectors, textures, lost=[8])["layers"], [])

    def test_numbers_that_change(self):
        rising = NEVER | {"incrementingValue": 1, "incrementingLastValue": 9.0, "incrementingSpeed": 0.5}
        change = {
            "materialPropertyName": "_Layer1_Translate",
            "propertyType": 1,
            "animationElement": [rising | {"element": 3}],
        }
        color = {
            "materialPropertyName": "_Layer1_Blend",
            "propertyType": 0,
            "animationElement": [rising | {"element": 0}],
        }
        unknown = change | {"materialPropertyName": "_Layer9_Blend"}
        vectors = {"_Layer1_Blend": [1, 0, 0, 0], "_Layer1_Translate": [0.1, 0, 0, 7]}
        moves = {"animations": [change, color, unknown]}
        layer = self.make(vectors=vectors, textures={"_Layer1_Tex": 7}, moves=moves)["layers"][0]
        self.assertEqual([layer["move"], layer["blend"]], [[0.1, 0, 0, ["r", 0, 0.5]], [1, 0, 0, 0]])

    def test_the_picture_comes_from_the_card_if_the_material_has_none(self):
        self.assertEqual(self.make(lost=[1])["main"], 99)
        self.assertIsNone(self.make(lost=[1, 99]))


class Other(unittest.TestCase):
    def test_a_picture_that_stands_still_and_an_unknown_program(self):
        self.assertEqual(look(material(a.STILL, textures={"_MainTex": 5, "_MaskTex": 6})), {"main": 5})
        self.assertIsNone(look(material("Something/New", textures={"_MainTex": 5})))

    def test_part_of_a_picture(self):
        tree, shader = material(a.STILL, textures={"_MainTex": 5})
        tree["m_SavedProperties"]["m_TexEnvs"][0][1].update(
            m_Scale={"x": 0.5, "y": 1.0}, m_Offset={"x": 0.25, "y": 0.0}
        )
        self.assertEqual(look((tree, shader))["area"], [0.5, 1, 0.25, 0])


class Effects(unittest.TestCase):
    def make(self, keywords=(), numbers=(), vectors=(), **textures):
        main = {"_MainTex": 1, "_MaskTex": 2}
        return look(material(a.EFFECTS, keywords, numbers, vectors, main | {f"_{k}": v for k, v in textures.items()}))

    def test_an_effect_scrolls_turns_or_flows(self):
        numbers = {
            "_Fx1_ScrollRotateFlow": 2.0,
            "_Fx1_FlowScrollX": 3.0,
            "_Fx1_Intensity": 2.0,
            "_Fx2_ScrollRotate": 1.0,
            "_Fx2_RotSpeed": 4.0,
            "_Fx2_RotationX": -0.25,
            "_Fx3_ScrollY": -2.0,
            "_TimeScale": 0.5,
        }
        vectors = {"_Fx1_Color": [1, 0.5, 0.25, 0.5]}
        found = self.make((), numbers, vectors, Fx1_Tex=3, Fx1_FlowMap=4, Fx2_Tex=5, Fx3_Tex=6)
        one, two, three = found["effects"]
        self.assertEqual([one["color"], one["flow"], one["flowAt"]], [[1, 0.5, 0.25, 0], 4, [0, 0, 0, 1, 1]])
        self.assertEqual(one["scroll"], [0, 0.075, 0])
        self.assertEqual(two["turn"], [0.1, 0.25, 1])
        self.assertEqual(three["scroll"], [0, 0, -0.05])
        self.assertFalse({"covers", "mix", "glow", "warp", "adds"} & found.keys())

    def test_effects_that_cover_the_picture_keep_their_strength(self):
        numbers = {"_Fx3_Intensity": 2.0, "_Fx3_ColorIntensity": 3.0, "_Fx4_Intensity": 0.5, "_Fx4_AddAlpha": 0.0}
        vectors = {"_Fx3_Color": [1, 1, 0, 0.5], "_Fx4_Color": [1, 0, 0, 0.5]}
        found = self.make(["FX3_ALPHABLEND", "LAYER4"], numbers, vectors, Fx3_Tex=6, Fx4_Tex=7)
        self.assertEqual([e.get("color") for e in found["effects"]], [None, None, [3, 3, 0, 1], [1, 0, 0, 0.5]])
        self.assertEqual([found["covers"], found["adds"]], [1, 1])

    def test_an_effect_without_light_can_still_push_the_picture(self):
        numbers = {"_Fx1_Intensity": 0.0, "_Fx1_Distortion": 0.05, "_Fx1_Invert": 1.0, "_Fx2_Intensity": 0.0}
        one, two, three = self.make((), numbers, Fx1_Tex=3, Fx2_Tex=4)["effects"]
        self.assertEqual([one["push"], one["invert"], two, three], [0.05, 1, {}, {}])

    def test_swaying_and_pulsing(self):
        pulse = {"PusleAmount": 1.0, "PusleRate": 40.0, "PusleClip": 0.25, "OscillationSpeed": 20.0}
        numbers = {f"_Fx{i}_{k}": v for i in (1, 2) for k, v in pulse.items()} | {
            "_Fx1_ScrollRotateFlow": 1.0,
            "_Fx2_ScrollRotate": 1.0,
        }
        one, two, _ = self.make((), numbers, {"_Fx1_Oscillation": [2, 0, 0.5, 0]}, Fx1_Tex=3, Fx2_Tex=4)["effects"]
        self.assertEqual([one["sway"], two["sway"]], [[1, 2, 0, 0.5, 0], [1, 1, 1, 0, 0]])
        # The game clips the second effect the other way round when it turns.
        self.assertEqual([one["pulse"], two["pulse"]], [[1, 2, 1, 0.25], [1, 2, 1, -0.25]])

    def test_what_applies_to_all_of_them(self):
        numbers = {"_Fx2_Blend": 0.5, "_FxBrightness": 0.1, "_FxIntensity": 2.0}
        found = self.make((), numbers, {"_DistortionVector": [1, 0, 1, 1]}, Fx1_Tex=3)
        self.assertEqual([found["mix"], found["glow"], found["warp"]], [[0.5, 0], 0.2, [1, 0]])


if __name__ == "__main__":
    unittest.main()
