import itertools
import unittest

import card_frames as f

numbers = itertools.count(1000)
NONE = {"m_FileID": 0, "m_PathID": 0}
WHITE = (1, 1, 1, 1)


def thing(name, number=0, at=f.NOWHERE, mesh=None, materials=(), below=(), scripts=(), **more):
    node = {"name": name, "active": True, "drawn": bool(mesh), "ids": {number or next(numbers)}, "at": at}
    node |= {"mesh": mesh, "materials": list(materials), "below": list(below), "scripts": list(scripts)}
    return node | more


def moved(x=0, y=0, z=0):
    return [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z]


def material(shader, first="paper", second=None, **more):
    places = ([1, 1], [0, 0])
    textures = {"_MainTex": (first, *places)} | ({"_SecondTex": (second, *places)} if second else {})
    return {"shader": shader, "textures": textures, "floats": {}, "colors": {"_Color": WHITE}} | more


PLAIN, TWO = "Custom/Card/UnlitTexture", "Custom/Card/Unlit_2Texture2uv"
MATERIALS = {
    "front": material(PLAIN, "mage"),
    "back": material(PLAIN, "back"),
    "art": material("Custom/Card/Unlit_Portrait", "some art", "shade"),
    "around": material(PLAIN, "mage"),
    "plate": material(TWO, "stone", "default mark"),
    "gem": material("Hero/Diffuse/DiffuseAlphaMaskScroller", "gems", colors={"_tint": (1, 0, 0, 1)}),
    "glow": material("Some/Light"),
    "shade": material("Hero/Multiply/Multiply", "soft"),
}


def actor(**fields):
    indexes = {"m_cardFrontMatIdx": 0, "m_cardBackMatIdx": 1, "m_portraitMatIdx": 1, "m_portraitFrameMatIdx": 0}
    pointers = {name: {"m_FileID": 0, "m_PathID": number} for name, number in fields.items()}
    return "Actor", indexes | {"m_premiumRibbon": -1} | pointers


def draw(*things, classes=("mage",), marks=("default mark",), around_art=False, more=(), **fields):
    tree = thing("card", below=things, scripts=[actor(**fields), *more])
    return f.frame(tree, MATERIALS, set(classes), set(marks), around_art)


class Places(unittest.TestCase):
    def test_a_quarter_turn_around_y(self):
        half = 0.5**0.5
        turned = f.matrix((5, 6, 7), (0, half, 0, half), (2, 1, 1))
        self.assertEqual(f.rounded(turned), [0, 0, 1, 5, 0, 1, 0, 6, -2, 0, 0, 7])

    def test_one_place_in_another(self):
        double = f.matrix((1, 0, 0), (0, 0, 0, 1), (2, 2, 2))
        self.assertEqual(f.times(double, moved(3, 4, 5)), [2, 0, 0, 7, 0, 2, 0, 8, 0, 0, 2, 10])

    def test_what_is_no_number_is_not_rounded(self):
        with self.assertRaises(ValueError):
            f.rounded([float("nan")])


class Frames(unittest.TestCase):
    def test_the_front_has_the_texture_of_the_class_and_the_back_is_left_out(self):
        frame = draw(thing("front", 1, mesh="body", materials=["front", "back"]), m_cardMesh=1)
        (part,) = frame["parts"]
        self.assertEqual((part["use"], part["textures"], part["piece"]), (["class"], [[-1, 1, 1, 0, 0]], 0))
        self.assertEqual(part["split"], 0.5)

    def test_only_spells_have_it_around_the_art_too(self):
        portrait = thing("portrait", 2, mesh="oval", materials=["around", "art"])
        around, art = draw(portrait, m_portraitMesh=2)["parts"]
        self.assertNotIn("use", around)
        self.assertEqual(around["textures"], [["mage", 1, 1, 0, 0]])
        self.assertEqual((art["use"], [t[0] for t in art["textures"]]), (["art"], [-1, "shade"]))
        around, _ = draw(portrait, m_portraitMesh=2, around_art=True)["parts"]
        self.assertEqual(around["use"], ["class"])

    def test_a_diamond_card_brings_what_is_behind_its_scene(self):
        behind = thing("behind", 2, mesh="oval", materials=["plate"])
        (part,) = draw(behind, marks=(), m_portraitMeshRTT_background=2)["parts"]
        self.assertEqual((part["use"], part["only"]), (["backdrop"], ["model"]))
        self.assertEqual([texture[0] for texture in part["textures"]], [-1, "default mark"])

    def test_the_icon_of_the_set_is_the_second_texture(self):
        (part,) = draw(thing("plate", mesh="plate", materials=["plate"]))["parts"]
        self.assertEqual((part["use"], [t[0] for t in part["textures"]]), (["mark"], ["stone", -1]))

    def test_the_strength_of_the_second_texture_goes_with_its_color(self):
        about = {"floats": {"_BlendIntensity": 0.5}, "colors": {"_SecondTint": (1, 1, 1, 0.8)}}
        self.assertEqual(f._paint("two", material(TWO, second="b") | about)["colors"], [[1, 1, 1, 1], [1, 1, 1, 0.4]])
        darker = material(f.ONLY_DARKER, second="b") | about
        self.assertEqual(f._paint("two", darker)["colors"][1], [0.5, 0.5, 0.5, 0.4])

    def test_what_some_cards_have_comes_with_its_condition(self):
        gem = thing("gem", 3, mesh="gem", materials=["gem"], drawn=False, active=False)
        hidden = thing("light", mesh="light", materials=["front"], active=False)
        switched_off = thing("shape", mesh="shape", materials=["front"], drawn=False)
        frame = draw(gem, hidden, switched_off, thing("glow", mesh="glow", materials=["glow"]), m_rarityGemMesh=3)
        (part,) = frame["parts"]
        self.assertEqual((part["only"], part["use"], part["colors"]), (["gem"], ["gem"], [[1, 0, 0, 1]]))

    def test_conditions_add_up_on_the_way_down(self):
        icon = thing("icon", 5, mesh="icon", materials=["front"])
        slot = thing("slot", 4, below=[icon], scripts=[("Rune", {"m_runeRenderer": {"m_PathID": 5}})])
        two = thing("two", 7, below=[slot], active=False)
        slots = ("RuneSlotVisual", {"m_deckRuneSlots": [{"m_PathID": 99}, {"m_PathID": 4}]})
        banner = ("CardRuneBanner", {"m_runeSlotVisuals": [{"m_PathID": 98}, {"m_PathID": 7}]})
        runes = thing("runes", 6, below=[two], scripts=[slots, banner], active=False)
        (part,) = draw(runes, m_cardRuneBanner=6)["parts"]
        self.assertEqual((part["only"], part["use"]), (["runes", "2 runes"], ["rune 2"]))
        self.assertEqual(part["textures"][0][0], -1)

    def test_what_can_be_seen_through_comes_last_and_the_lowest_first(self):
        things = [
            thing("shade", at=moved(y=1), mesh="s1", materials=["shade"]),
            thing("lower shade", mesh="s2", materials=["shade"]),
            thing("high", at=moved(y=2), mesh="p1", materials=["front"]),
            thing("low", at=moved(y=-1), mesh="p2", materials=["front"]),
        ]
        self.assertEqual([part["mesh"] for part in draw(*things)["parts"]], ["p2", "p1", "s2", "s1"])


def words(**more):
    fields = {
        "m_FontSize": 60,
        "m_CharacterSize": 2.0,
        "m_Width": 2.0,
        "m_Height": 0.5,
        "m_LineSpacing": 1,
        "font": "f",
    }
    color = {"r": 1, "g": 1, "b": 0.5, "a": 1}
    fields |= {"m_TextColor": color, "m_OutlineColor": color, "m_OutlineSize": 3, "m_MinFontSize": 15}
    switches = ["ResizeToFit", "ResizeToFitAndGrow", "RenderToTexture", "WordWrap", "Outline", "Underwear"]
    fields |= {f"m_{name}": 0 for name in switches} | {"m_LocalizedSettings": {"m_LocaleAdjustments": []}}
    return fields | more


def adjusted(locale, **more):
    own = {"m_Locale": locale, "m_Width": 0, "m_Height": 0, "m_LineSpaceModifier": 1, "m_FontSizeModifier": 1}
    offset = {"x": 0, "y": 0, "z": 0}
    return own | {"m_ResizeToFitWidthModifier": 1, "m_PositionOffset": offset} | more


class Texts(unittest.TestCase):
    def text(self, *things, **fields):
        name = thing("name", 9, at=moved(1, 2, 3), scripts=[("UberText", words(**fields))])
        return draw(name, *things, m_nameTextMesh=9)["texts"]["name"]

    def test_a_simple_one(self):
        expected = {"at": moved(1, 2, 3), "width": 2, "height": 0.5, "size": 0.12, "lines": 1, "font": "f"}
        self.assertEqual(self.text(), expected | {"color": [1, 1, 0.5, 1]})

    def test_one_that_has_to_fit(self):
        cut = {"m_Underwear": 1, "m_UnderwearWidth": 0.2, "m_UnderwearHeight": 0.3, "m_UnderwearFlip": 0}
        text = self.text(m_ResizeToFit=1, m_WordWrap=1, m_Outline=1, **cut)
        expected = {"smallest": 0.03, "wraps": True, "cut": [0.2, 0.3], "cutAtTop": False}
        expected |= {"outline": 0.05, "outlineColor": [1, 1, 0.5, 1]}
        self.assertEqual({key: text[key] for key in expected}, expected)

    def test_a_bent_one_is_on_its_mesh(self):
        banner = thing("banner", 8, at=moved(4), mesh="banner", materials=["front"])
        text = self.text(banner, m_RenderToTexture=1, m_RenderOnObject={"m_PathID": 8})
        self.assertEqual((text["mesh"], text["at"], text["size"]), ("banner", moved(4), 0.114))

    def test_only_the_numbers_for_english_count(self):
        ours = adjusted(
            0, m_Height=0.4, m_LineSpaceModifier=0.8, m_FontSizeModifier=0.5, m_ResizeToFitWidthModifier=0.7
        )
        ours["m_PositionOffset"] = {"x": 0, "y": -1, "z": 0}
        text = self.text(m_LocalizedSettings={"m_LocaleAdjustments": [adjusted(3, m_Width=9), ours]})
        found = [text[key] for key in ("width", "height", "size", "lines", "share", "at")]
        self.assertEqual(found, [2, 0.4, 0.06, 0.8, 0.7, moved(1, 1, 3)])


if __name__ == "__main__":
    unittest.main()
