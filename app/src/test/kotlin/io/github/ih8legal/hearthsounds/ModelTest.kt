package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.models.ModelClock
import io.github.ih8legal.hearthsounds.models.ModelList
import io.github.ih8legal.hearthsounds.models.ModelPaint
import io.github.ih8legal.hearthsounds.models.ModelProgram
import io.github.ih8legal.hearthsounds.models.ModelThing
import kotlinx.serialization.json.Json
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

/** The scenes on diamond cards. */
class ModelTest {
    private val list =
        Json { ignoreUnknownKeys = true }.decodeFromString<ModelList>(
            """{"version": "1", "servers": ["https://a/"], "files": [{"key": "aabb", "start": 5}],
            "pieces": [[0, 10, 20], [0, 30, 40]],
            "textures": [[0, 64, 32, 10, 0, 1, 100, 200], [0, 256, 8, 4, 1, 1, 300, 400], [0, 16, 16, 4, 0, 0, 500, 600]],
            "meshes": [{"points": [1, 4, 288, 9], "corners": [0, 6, 2], "pieces": [[0, 6], [6, 12]], "at": [0, 4, 32], "uv": [24, 2, 32], "uv2": [26, 2, 32], "number": [28, 4, 32]}],
            "cards": {"ID": 0},
            "models": [{"length": 10, "idle": [2, 8], "view": [0, 0.3, 3], "clear": [1, 0, 0.5], "backdrop": 0, "plane": 0,
              "recordings": [{"texture": 1, "points": 100, "frames": 5, "rate": 10, "span": 5.5}],
              "things": [
                {"mesh": 0, "piece": 1, "paint": {"cuts": true}, "when": [[1, 3], [5, 6]],
                  "at": [[1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0], [3, 1, 0, 0, 4, 0, 1, 0, 0, 0, 0, 1, 2]]},
                {"mesh": 0, "piece": 0, "every": 4, "blend": [1, 10, 1, 10], "cull": 0, "flat": true, "recording": 0,
                  "at": [[0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0], [4, 1, 0, 0, 8, 0, 1, 0, 0, 0, 0, 1, 0]],
                  "paint": {"main": {"texture": 0, "part": [0.5, 1, 0.5, 0], "roll": [0.25, 0.25]},
                    "mask": {"texture": 2, "part": [1, 1, 0, 0], "second": true, "swap": true, "whole": true},
                    "color": [[0, 1, 1, 1, 0], [2, 1, 1, 1, 1]], "ready": true}},
                {"mesh": 0, "piece": 0, "at": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0],
                  "paint": {"look": {"main": 0, "effects": [{"texture": 2}]}, "part": [1, 0.5, 0, 0.5], "solid": true}}
              ]}]}""",
        )
    private val model = checkNotNull(list.model("ID"))
    private val moving = model.things[1]

    private fun program(thing: ModelThing) = ModelProgram(thing.paint) { number -> list.texture(number).let { it.tilesAcross to it.tilesUp } }

    @Test
    fun `the list says what a card's scene needs`() {
        assertNull(list.model("OTHER"))
        assertEquals(setOf(0, 1, 2), model.textures)
        assertEquals(listOf(setOf(0), listOf(1f, 0f, 0.5f), 0, null), listOf(model.meshes, model.clear, model.backdrop, model.wall))
        assertEquals(16L..35L, list.piece(0).range)
        val mesh = list.mesh(0)
        assertEquals(listOf(listOf(0, 6), listOf(6, 12), listOf(6, 12)), listOf(0, 1, 2).map(mesh::piece))
        assertEquals(listOf(1, 4, 288, 0, 6, 2, 18), with(mesh) { listOf(pointsPiece, pointsStart, pointsSize, cornersPiece, cornersStart, cornerSize, cornerCount) })
        assertEquals(listOf(1, 4, 9, 32, 0, 6, 2, 18), with(mesh.asMesh()) { listOf(pointsPiece, pointsStart, pointCount, pointSize, cornersPiece, cornersStart, cornerSize, cornerCount) })
        assertEquals(listOf(listOf(24, 2), listOf(26, 2)), with(mesh.asMesh()) { listOf(uv, uv2) })
    }

    @Test
    fun `a thing goes straight from one moment to the next`() {
        val thing = model.things.first()
        assertEquals(listOf(0f, 0f, 2f, 4f, 4f), listOf(0.0, 1.0, 2.0, 3.0, 9.0).map { thing.place(it, 0.0)[3] })
        assertEquals(12, thing.place(2.0, 0.0).size)
        assertEquals(listOf(false, true, false, true, false), listOf(0.9, 1.0, 3.0, 5.5, 6.0).map(thing::isThere))
        assertTrue(moving.isThere(0.0))
        // It has a time of its own, which doesn't care about the moment in the scene.
        assertEquals(listOf(2f, 6f, 2f), listOf(1.0, 3.0, 9.0).map { moving.place(0.0, it)[3] })
    }

    @Test
    fun `a recording goes from frame to frame and starts again`() {
        val recording = model.recordings.single()
        for ((moment, expected) in mapOf(0.0 to Triple(0, 1, 0f), 0.25 to Triple(2, 3, 0.5f), 0.475 to Triple(4, 0, 0.5f), 0.7 to Triple(1, 2, 0.5f))) {
            val (frame, next, share) = recording.at(moment)
            assertEquals("$moment", expected.first to expected.second, frame to next)
            assertEquals(expected.third, share, 0.001f)
        }
    }

    /** Always repeats what it can. */
    private val eager =
        object : Random() {
            override fun nextBits(bitCount: Int) = 0
        }

    private fun ModelClock.pass(seconds: Double) = repeat((seconds * 20).toInt()) { goTo(time.also { time += 50_000_000 }) }

    private var time = 1_000_000_000_000L

    @Test
    fun `the first time a scene goes right through`() {
        val clock = ModelClock(model.length, model.idle, eager)
        clock.pass(9.05)
        assertEquals(9.0, clock.moment, 0.001)
        clock.pass(2.0)
        assertEquals(1.0, clock.moment, 0.001)
        assertEquals(11.0, clock.seconds, 0.001)
    }

    @Test
    fun `after that the quiet part can come again`() {
        val clock = ModelClock(model.length, model.idle, eager)
        clock.pass(18.55)
        assertEquals(2.5, clock.moment, 0.001)
        clock.pass(6.0)
        assertEquals(2.5, clock.moment, 0.001)
        // Without a quiet part it just starts again.
        val plain = ModelClock(model.length, null, eager)
        plain.pass(18.55)
        assertEquals(8.5, plain.moment, 0.001)
    }

    @Test
    fun `the quiet part can also be the last one`() {
        val clock = ModelClock(10f, listOf(7f, 10f), eager)
        clock.pass(12.05)
        assertEquals(2.0, clock.moment, 0.001)
        clock.pass(8.5)
        assertEquals(7.5, clock.moment, 0.001)
    }

    @Test
    fun `even a very short scene never leaves itself`() {
        val clock = ModelClock(0.03f, null)
        repeat(50) {
            clock.pass(0.05)
            assertTrue("${clock.moment}", clock.moment in 0.0..<0.03)
        }
    }

    @Test
    fun `it goes on where it was after a pause`() {
        val clock = ModelClock(model.length, model.idle)
        clock.pass(1.05)
        time += 60_000_000_000
        clock.pass(1.0)
        assertEquals(2.0, clock.moment, 0.11)
    }

    @Test
    fun `a program only has the steps of its paint`() {
        val program = program(moving)
        assertEquals(mapOf("mainTexture" to 0, "maskTexture" to 2), program.textures)
        for (step in listOf("texture(mainTexture, p)", "t *= texture(maskTexture, spot(b, maskX, maskY))", "t *= color", "(t.rgb + light) * t.a")) {
            assertTrue(step, step in program.fragment)
        }
        for (other in listOf("effectTexture", "glowTexture", "recording", "smoothstep")) assertFalse(other, other in program.fragment)
        assertEquals("#version 300 es", program.fragment.lines().first())
        assertEquals("#version 300 es", ModelProgram.VERTEX.lines().first())
    }

    private fun program(more: String): ModelProgram {
        val paint = """{"main": {"texture": 0, "part": [1, 1, 0, 0]}, "color": [1, 1, 1, 0.5], $more}"""
        return ModelProgram(Json.decodeFromString<ModelPaint>(paint)) { true to true }
    }

    @Test
    fun `only the color can say how see-through something is`() {
        val (usual, even) = listOf(false, true).map { program(""""even": $it""") }
        assertFalse("t.a = color.a;" in usual.fragment)
        assertTrue("t.a = color.a;" in even.fragment)
    }

    @Test
    fun `a texture without a color of its own isn't multiplied with one`() {
        val second = """"texture": 1, "part": [1, 1, 0, 0]"""
        val pushes = program(""""with": {$second, "by": [0.1, 0.1]}, "dissolve": [0.2, 0.1], "dissolvesWithSecond": true""")
        assertTrue("float k = s.a;" in pushes.fragment)
        assertFalse("s *= withColor;" in pushes.fragment)
        assertTrue("s *= withColor;" in program(""""with": {$second, "color": [1, 0, 0, 1]}""").fragment)
    }

    @Test
    fun `a mask only says how much can be seen`() {
        val mask = """"with": {"texture": 1, "part": [1, 1, 0, 0], "fades": true}"""
        assertTrue("t.a *= s.a;" in program(mask).fragment)
        assertTrue("float all = color.a * s.a;" in program("""$mask, "mixed": true""").fragment)
    }

    @Test
    fun `a texture is placed before it is swapped, and then it moves`() {
        val numbers = program(""""mask": {"texture": 1, "part": [2, 1, 0, 0.7], "swap": true, "roll": [0.1, 0]}""").numbers(moment = 0.0, seconds = 1.0)
        assertArrayEquals(floatArrayOf(0f, 1f, 0.8f), numbers.getValue("maskX"), 0.0001f)
        assertArrayEquals(floatArrayOf(2f, 0f, 0f), numbers.getValue("maskY"), 0.0001f)
    }

    @Test
    fun `textures move on, and only start again where they tile`() {
        val numbers = program(moving).numbers(moment = 1.0, seconds = 10.0)
        assertArrayEquals(floatArrayOf(0.5f, 0f, 0.5f + 0.5f), numbers.getValue("mainX"), 0.0001f)
        assertArrayEquals(floatArrayOf(0f, 1f, 2.5f), numbers.getValue("mainY"), 0.0001f)
        assertArrayEquals(floatArrayOf(1f, 1f, 1f, 0.5f), numbers.getValue("color"), 0.0001f)
        assertArrayEquals(floatArrayOf(0f), numbers.getValue("light"), 0f)
    }

    @Test
    fun `what cuts a hole paints nothing`() {
        val program = program(model.things.first())
        assertTrue("o = vec4(0.0)" in program.fragment)
        assertEquals(emptyMap<String, Int>(), program.textures)
        assertEquals(emptyMap<String, FloatArray>(), program.numbers(1.0, 1.0))
    }

    @Test
    fun `a thing can look like golden art`() {
        val program = program(model.things.last())
        assertEquals(setOf(0, 2), program.textures.values.toSet())
        assertArrayEquals(floatArrayOf(1f, 0.5f, 0f, 0.5f), program.numbers(0.0, 0.0).getValue("part"), 0f)
        val lines = program.fragment.lines()
        assertEquals("#version 300 es", lines.first())
        assertTrue(lines.any { it.startsWith("  o = ") && it.endsWith(", 1.0);") })
        // These words are only in Android's own language.
        for (word in listOf("half", ".eval(", "uniform shader", "window")) assertFalse(word, word in program.fragment)
    }
}
