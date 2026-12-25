package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.art.Affine
import io.github.ih8legal.hearthsounds.art.ArtList
import io.github.ih8legal.hearthsounds.art.Look
import io.github.ih8legal.hearthsounds.art.LookShader
import io.github.ih8legal.hearthsounds.art.Value
import io.github.ih8legal.hearthsounds.art.ValueReader
import kotlin.math.PI
import kotlinx.serialization.json.Json
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class LookTest {
    private fun value(json: String): Value = Json.decodeFromString(ValueReader, json)

    private fun look(json: String): Look = Json.decodeFromString(json)

    private fun Affine.of(
        x: Float,
        y: Float,
    ) = floatArrayOf(ax * x + bx * y + cx, ay * x + by * y + cy)

    private fun assertAt(
        x: Float,
        y: Float,
        found: FloatArray,
    ) = assertArrayEquals(floatArrayOf(x, y), found, 0.0001f)

    @Test
    fun `numbers can stand still or rise`() {
        assertEquals(0.5f, value("0.5").at(12.0))
        assertEquals(4f, value("""["r", 1, 0.25]""").at(12.0))
    }

    @Test
    fun `a curve goes through its points and starts again`() {
        val curve = value("""["c", 1, 0, 0, 2, 3, 4, 2, 0, 5, 0, 0, 0]""")
        assertEquals(0f, curve.at(1.0), 0.0001f)
        assertEquals(2f, curve.at(2.0), 0.0001f) // Both slopes are what a straight line has.
        assertEquals(4f, curve.at(3.0), 0.0001f)
        assertEquals(2f, curve.at(4.0), 0.0001f) // It leaves and arrives level, so half the way is in the middle.
        assertEquals(curve.at(2.5), curve.at(6.5), 0.0001f)
        assertEquals(curve.at(4.5), curve.at(0.5), 0.0001f)
    }

    @Test
    fun `a curve can jump`() {
        val curve = value("""["c", 0, 1, 1e9, 1e9, 1, 5, 1e9, 1e9, 2, 5, 0, 0]""")
        assertEquals(1f, curve.at(0.9))
        assertEquals(5f, curve.at(1.1))
    }

    @Test
    fun `a number that wanders stays inside its ends and doesn't jump`() {
        val wander = value("""["n", 2, -1, 3, 0.7]""")
        val steps = List(2_000) { wander.at(it * 0.01) }
        assertTrue(steps.all { it in -1f..3f })
        assertTrue(steps.max() > 2f && steps.min() < 0f)
        assertTrue(steps.zipWithNext().all { (a, b) -> kotlin.math.abs(a - b) < 0.2f })
        assertEquals(wander.at(5.0), value("""["n", 2, -1, 3, 0.7]""").at(5.0))
    }

    @Test
    fun `a layer is turned and sized around its middle, and then moved`() {
        val layer = look("""{"main": 0, "layers": [{"texture": 1, "turn": [${PI / 2}, 0, 0.5, 0.5], "size": [2, 2, 0.5, 0.5]}]}""").layers.single()
        assertAt(0.5f, 0.5f, layer.place(0.0, Affine.NONE).of(0.5f, 0.5f))
        assertAt(0.5f, -0.5f, layer.place(0.0, Affine.NONE).of(1f, 0.5f))

        // The middle moves along, so only the last two numbers move the layer against it.
        val moved = look("""{"main": 0, "layers": [{"texture": 1, "move": [["r", 0, 0.1], 0, 0, 0.25], "size": [2, 2, 0.5, 0.5]}]}""")
        assertAt(0.5f, 0.75f, moved.layers.single().place(3.0, Affine.NONE).of(0.2f, 0.5f))
    }

    @Test
    fun `a layer can follow the one below it`() {
        val layers = look("""{"main": 0, "layers": [{"move": [0, 0, 0.4, 0]}, {"texture": 1, "inherit": 0.5}]}""").layers
        val below = layers[0].place(0.0, Affine.NONE)
        assertNull(layers[0].texture)
        assertAt(0.9f, 0.5f, below.of(0.5f, 0.5f))
        assertAt(0.7f, 0.5f, layers[1].place(0.0, below).of(0.5f, 0.5f))
    }

    @Test
    fun `an effect can scroll, turn and swing`() {
        val effects =
            look(
                """{"main": 0, "effects": [
                {"texture": 1, "size": [2, 4], "scroll": [0, 0.1, 0]},
                {"texture": 1, "size": [1, 1], "turn": [${PI / 2}, 0.5, 0.5]},
                {"texture": 1, "sway": [${PI / 2}, 0.2, 0.1, 0.3, 0], "pulse": [1, ${PI / 2}, 1, 0]}]}""",
            ).effects
        assertAt(1.4f, 2f, effects[0].place(2.0).of(0.5f, 0.5f))
        assertAt(0.5f, 0f, effects[1].place(1.0).of(1f, 0.5f))
        assertAt(1f, 0.6f, effects[2].place(1.0).of(0.5f, 0.5f))
        assertEquals(1f, effects[2].strength(1.0), 0.0001f)
        assertEquals(0f, effects[2].strength(3.0), 0.0001f)
        assertEquals(1f, effects[0].strength(3.0))
    }

    /** Android refuses numbers that the program doesn't ask for, or the wrong amount of them. */
    @Test
    fun `the program gets exactly the numbers it asks for`() {
        val looks =
            listOf(
                """{"main": 0}""",
                """{"main": 0, "mask": 1, "layers": [{"texture": 2}]}""",
                """{"main": 0, "mask": 1, "layers": [{"texture": 2, "flow": 3}, {}, {"texture": 4, "inherit": 1}]}""",
                """{"main": 0, "mask": 1, "effects": [{"texture": 2}, {}, {"texture": 2, "flow": 3, "push": 1}]}""",
                """{"main": 0, "effects": [{}, {}, {"texture": 2}, {"texture": 3}], "covers": 1, "adds": 1}""",
            )
        val floats = mapOf("float3" to 3, "float4" to 4)
        for (json in looks) {
            val shader = LookShader(look(json)) { 64 to 32 }
            val asked =
                Regex("""uniform (float\d) (\w+)(?:\[(\d+)])?;""").findAll(shader.source).associate {
                    val (type, name, count) = it.destructured
                    name to floats.getValue(type) * (count.toIntOrNull() ?: 1)
                }
            assertEquals(json, asked, shader.numbers(1.5).mapValues { it.value.size } + ("window" to 4))
            val pictures = Regex("""uniform shader (\w+);""").findAll(shader.source).map { it.groupValues[1] }.toSet()
            assertEquals(json, pictures, shader.textures.keys)
            assertEquals(json, look(json).textures, shader.textures.values.toSet())
            for (picture in pictures) assertTrue("$json $picture", "$picture.eval(" in shader.source)
        }
    }

    @Test
    fun `a set's list knows each card's looks and where the textures are`() {
        val list =
            Json.decodeFromString<ArtList>(
                """{"version": "37.2", "servers": ["https://one/"], "files": [{"key": "abcdef", "start": 100}],
                "textures": [[0, 512, 256, 10, 0, 1, 70000, 8]],
                "cards": {"EX1_298": {"golden": {"main": 0}}}}""",
            )
        assertEquals(0, list.look("EX1_298", "golden")?.main)
        assertNull(list.look("EX1_298", "signature"))
        assertNull(list.look("CS2_029", "golden"))
        val texture = list.texture(0)
        assertEquals(512 to 256, texture.width to texture.height)
        assertTrue(texture.tilesAcross)
        assertFalse(texture.tilesUp)
        assertEquals("ab/cd/abcdef", texture.place.path)
        assertEquals(70_102L..70_109L, texture.place.range)
    }
}
