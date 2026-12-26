package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.cards.CardLayer
import io.github.ih8legal.hearthsounds.cards.CardLook
import io.github.ih8legal.hearthsounds.cards.FrameList
import io.github.ih8legal.hearthsounds.cards.PartPaint
import io.github.ih8legal.hearthsounds.cards.becomesHero
import io.github.ih8legal.hearthsounds.cards.face
import io.github.ih8legal.hearthsounds.data.Card
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.IOException

class CardFaceTest {
    private fun card(
        type: String = "MINION",
        set: String = "CORE",
        classes: List<String> = listOf("MAGE"),
        rarity: String = "RARE",
        kinds: List<String> = emptyList(),
        runes: String? = null,
        text: String? = null,
        cost: Int? = 3,
        attack: Int? = null,
        health: Int? = null,
        armor: Int? = null,
    ) = Card("ID", "Name", set, classes, type, rarity, cost, attack, health, armor, text, kinds, runes)

    @Test
    fun `a minion with everything`() {
        val card = card(kinds = listOf("MECHANICAL", "BEAST"), attack = 0, health = 4, text = "[x]Hi.\nYou.", runes = "2 Blood, 1 Frost")
        val face = card.face(CardLook(7, listOf("elite", "ZERG")))
        assertEquals(
            setOf("elite", "ZERG", "cost", "attack", "health", "gem", "faction", "runes", "3 runes", "kinds"),
            face.has,
        )
        assertEquals("ZERG", face.faction)
        assertEquals(listOf("Blood", "Blood", "Frost"), face.runes)
        assertEquals(
            mapOf("cost" to "3", "attack" to "0", "health" to "4", "name" to "Name", "text" to "[x]Hi.\nYou.", "kinds" to "Mech\nBeast"),
            face.texts,
        )
    }

    @Test
    fun `a spell has a place for its school or not`() {
        val fire = card("SPELL", kinds = listOf("FIRE"), rarity = "FREE").face(CardLook())
        assertEquals(setOf("cost", "no gem", "school"), fire.has)
        assertEquals("Fire", fire.texts["kind"])
        assertEquals(setOf("cost", "gem", "no school"), card("SPELL").face(CardLook()).has)
    }

    @Test
    fun `more than two classes share the neutral frame`() {
        val face = card(classes = listOf("DRUID", "MAGE", "ROGUE")).face(CardLook())
        assertEquals(listOf("NEUTRAL"), face.classes)
        assertEquals(setOf("cost", "gem", "classes"), face.has)
        assertEquals(listOf("DRUID", "MAGE"), card(classes = listOf("DRUID", "MAGE")).face(CardLook()).classes)
    }

    @Test
    fun `hero skins have their own frame`() {
        val skin = card("HERO", "HERO_SKINS", cost = null).face(CardLook())
        assertEquals("SKIN", skin.kind)
        assertEquals(setOf("gem"), skin.has)
        assertFalse(card("HERO", "HERO_SKINS").becomesHero)
        assertEquals("All", card(kinds = listOf("ALL")).face(CardLook()).texts["kind"])
    }

    @Test
    fun `a hero card also has the frame that its hero has on the board`() {
        val hero = card("HERO", armor = 5)
        assertTrue(hero.becomesHero)
        assertEquals(listOf("HERO", "SKIN"), listOf(false, true).map { hero.face(CardLook(), onBoard = it).kind })
        assertFalse(card().becomesHero)
    }

    @Test
    fun `the page shows the text without its line breaks`() {
        assertEquals("Gain it. <b>Then</b> go.", card(text = "[x]Gain\u00a0it.\n\u00a0\u00a0<b>Then</b>\u00a0go.\u00a0").plainText)
        assertNull(card().plainText)
    }

    private val list =
        Json { ignoreUnknownKeys = true }.decodeFromString<FrameList>(
            """{"version": "1", "servers": ["https://a/"], "files": [{"key": "aabb", "start": 5}],
            "pieces": [[0, 10, 20], [0, 30, 40, 2, 9, 40, 50]],
            "textures": [[0, 64, 32, 10, 1, 0, 100, 200]],
            "meshes": [{"points": [1, 4, 9, 32], "corners": [0, 6, 2], "pieces": [[0, 6], [6, 12]], "uv": [24, 4]}],
            "fonts": [[1, 3, 500, 1.25, 0.9]],
            "frames": {"MINION": {
              "normal": {"parts": [
                {"mesh": 0, "piece": 0, "at": [1], "paint": "plain", "textures": [[-1, 1, 1, 0, 0]], "colors": [[1, 1, 1, 1]], "use": ["class"], "split": 0.5},
                {"mesh": 0, "piece": 1, "at": [1], "paint": "two", "textures": [[-1, 1, 1, 0, 0], [4, 2, 2, 0, 0]], "colors": [[1, 1, 1, 1], [0.5, 0.5, 0.5, 0.8]], "use": ["art"]},
                {"mesh": 0, "piece": 1, "at": [1], "paint": "two", "textures": [[5, 1, 1, 0, 0], [-1, 5, 5, -2, -0.5]], "colors": [[1, 1, 1, 1], [0.5, 0.5, 0.5, 0.8]], "use": ["mark"]},
                {"mesh": 0, "piece": 0, "at": [1], "paint": "gem", "textures": [[6, 1, 1, 0.5, 0.5]], "colors": [[1, 0.5, 0, 1]], "use": ["gem"], "only": ["gem"]},
                {"mesh": -1, "piece": 0, "at": [1], "paint": "clear", "textures": [[-1, 1, 1, 0, 0]], "colors": [[1, 1, 1, 1]], "only": ["runes", "2 runes"], "use": ["rune 2"]},
                {"mesh": -1, "piece": 0, "at": [1], "paint": "shadow", "textures": [null], "colors": [[0, 0, 0, 1]], "only": ["faction"], "use": ["faction icon"]}
              ], "texts": {"name": {"at": [1], "width": 2, "height": 0.5, "size": 0.1, "lines": 1, "font": 0, "color": [1, 1, 1, 1], "mesh": 3, "outline": 0.04, "outlineColor": [0, 0, 0, 1], "smallest": 0.05}}},
              "golden": {"parts": [{"mesh": 0, "piece": 2, "at": [1], "paint": "tint", "textures": [[8, 1, 1, 0, 0]], "colors": [[1, 1, 1, 1]], "use": ["class color"]}], "texts": {}},
              "diamond": {"parts": [
                {"mesh": 0, "piece": 0, "at": [1], "paint": "two", "textures": [[-1, 1, 1, 0, 0], [8, 1, 1, 0, 0]], "colors": [[1, 1, 1, 1], [1, 1, 1, 1]], "use": ["backdrop"], "only": ["model"]},
                {"mesh": 0, "piece": 1, "at": [1], "paint": "plain", "textures": [[-1, 1, 1, 0, 0]], "colors": [[1, 1, 1, 1]], "use": ["art"]},
                {"mesh": 0, "piece": 2, "at": [1], "paint": "plain", "textures": [[-1, 1, 1, 0, 0]], "colors": [[1, 1, 1, 1]], "use": ["model"], "only": ["model"]},
                {"mesh": 0, "piece": 0, "at": [1], "paint": "add", "textures": [[9, 1, 1, 0, 0]], "colors": [[1, 1, 1, 0.5]]}
              ], "texts": {}}}},
            "classes": {"MINION": {"MAGE": [20, 21], "DRUID": [22, 23]}},
            "factions": {"ZERG": [[30, 1, 1, 0, 0], [31, 0.5, 1, 0, 0]]},
            "runes": {"Blood": [40, 0.25, 1, 0, 0], "Frost": [41, 0.25, 1, 0.5, 0]},
            "gems": {"COMMON": [[1, 1, 0, 0], [0.6, 0.6, 0.6, 1]], "RARE": [[1, 1, 0.5, 0], [0.1, 0.5, 1, 1]]},
            "ribbons": {"MAGE": [0.4, 0.5, 0.7], "DRUID": [0.4, 0.3, 0.1]},
            "cards": {"ID": {"mark": 9, "traits": ["ZERG"]}}}""",
        )

    @Test
    fun `a card's own things go into its frame`() {
        val face = card(runes = "1 Blood, 1 Frost").face(list.look("ID"))
        val layers = list.layers(face, ArtVersion.NORMAL)
        assertEquals(listOf(20, CardLayer.ART, 5, 6, 41, 31), layers.map { it.first })
        assertEquals(listOf(CardLayer.NOTHING, 4, 9), layers.take(3).map { it.second })
        assertEquals(listOf(1f, 1f, 0.5f, 0f), layers[3].firstPart)
        assertEquals(listOf(0.1f, 0.5f, 1f, 1f), layers[3].color)
        assertEquals(listOf(0.25f, 1f, 0.5f, 0f), layers[4].firstPart)
        assertEquals(listOf(5, 9), layers[2].textures)
        assertNull(layers[0].right)
    }

    @Test
    fun `without an icon of its set the second texture has no effect`() {
        val layer = list.layers(card(rarity = "FREE").face(CardLook()), ArtVersion.NORMAL).last()
        assertEquals(listOf(CardLayer.NOTHING, 0f), listOf(layer.second, layer.secondColor[3]))
    }

    @Test
    fun `two classes share a card`() {
        val face = card(classes = listOf("DRUID", "MAGE")).face(CardLook())
        val body = list.layers(face, ArtVersion.NORMAL).first()
        assertEquals(listOf(23, 21, 0.5f), listOf(body.first, body.right, body.split))
        val ribbon = list.layers(face, ArtVersion.GOLDEN).single()
        assertEquals(PartPaint.TINT, ribbon.paint)
        assertEquals(listOf(listOf(0.4f, 0.3f, 0.1f, 1f), listOf(0.4f, 0.5f, 0.7f, 1f)), listOf(ribbon.color, ribbon.secondColor))
    }

    @Test
    fun `a diamond card has a scene instead of its art`() {
        val layers = list.layers(card().face(CardLook()), ArtVersion.DIAMOND)
        assertEquals(listOf(CardLayer.BACKDROP, CardLayer.MODEL, 9), layers.map { it.first })
        assertEquals(listOf(8, 9), layers.flatMap { it.textures })
        assertEquals(PartPaint.ADD, layers.last().paint)
    }

    @Test
    fun `places come from the list`() {
        val mesh = list.mesh(0)
        assertEquals(listOf(1, 4, 9, 32, 0, 6, 2, 18), with(mesh) { listOf(pointsPiece, pointsStart, pointCount, pointSize, cornersPiece, cornersStart, cornerSize, cornerCount) })
        assertEquals(listOf(6, 12), mesh.piece(5))
        assertEquals("aa/bb/aabb", list.piece(1).path)
        assertEquals(16L..35L, list.piece(0).range)
        assertEquals(64, list.texture(0).width)
        assertEquals(listOf(3, 500), with(list.font(0)) { listOf(start, size) })
        assertEquals(3, list.frame("MINION", ArtVersion.NORMAL).texts.getValue("name").mesh)
        assertThrows(IOException::class.java) { list.frame("SPELL", ArtVersion.NORMAL) }
    }
}
