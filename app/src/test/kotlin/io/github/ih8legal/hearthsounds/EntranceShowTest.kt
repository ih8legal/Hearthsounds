package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.entrances.Entrance
import io.github.ih8legal.hearthsounds.entrances.EntrancePainter
import io.github.ih8legal.hearthsounds.entrances.EntranceShow
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

/** How the best minions come into play. */
class EntranceShowTest {
    private val here = "[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]"
    private val plain = """{"main": {"texture": 1, "part": [1, 1, 0, 0]}}"""

    private fun entrance(
        things: String,
        more: String = """"length": 5, "lands": 2""",
    ) = Json.decodeFromString<Entrance>(
        """{"servers": ["https://a/"], "files": [{"key": "aabb", "start": 5}], "pieces": [[0, 10, 20]],
        "textures": [[0, 64, 32, 10, 0, 1, 100, 200], [0, 16, 16, 4, 0, 0, 500, 600]],
        "meshes": [{"points": [0, 0, 96, 3], "corners": [0, 0, 2], "pieces": [[0, 3]], "at": [0, 4, 32]}],
        "card": {"at": [[1, 1, 0, 0, 0, 0, 1, 0, 4, 0, 0, 1, 0], [2, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]], "when": [[1, 6]]},
        "things": [$things], $more}""",
    )

    private val system = """{"lasts": 1, "most": 100, "life": 1, "speed": 0, "size": 1, "color": [1, 0.5, 1, 1], "bursts": [{"at": 0, "count": 3}]"""

    /** Which things are painted at each of some moments, with how many squares or meshes. */
    private fun Entrance.painted(vararg moments: Double): List<Map<Int, Int>> {
        val show = EntranceShow(this, Random(1))
        return moments.map { moment ->
            val seen = mutableMapOf<Int, Int>()
            show.goTo(moment)
            show.paint(
                object : EntrancePainter {
                    override fun mesh(
                        thing: Int,
                        place: FloatArray,
                        tone: FloatArray,
                    ) {
                        seen.merge(thing, 1, Int::plus)
                    }

                    override fun squares(
                        thing: Int,
                        corners: FloatArray,
                        count: Int,
                    ) {
                        assertTrue(corners.size >= count * 4 * EntrancePainter.CORNER)
                        seen[thing] = count
                    }
                },
            )
            seen
        }
    }

    @Test
    fun `the file says where the minion is, and what it takes to paint everything`() {
        val found = entrance("""{"mesh": 0, "at": $here, "paint": $plain}, {"mesh": -2, "at": $here, "paint": {"main": {"texture": 0, "part": [1, 1, 0, 0]}}}""")
        assertEquals(listOf(false, true, true), listOf(0.5, 1.5, 5.5).map(found.card::isThere))
        assertEquals("it comes down", listOf(4f, 2f, 0f), listOf(1.0, 1.5, 3.0).map { found.card.place(it)[7] })
        assertEquals(setOf(0, 1), found.usedTextures)
        assertEquals("Unity's own meshes aren't in the list", setOf(0), found.usedMeshes)
    }

    @Test
    fun `the card doesn't wait until the last spark is gone`() {
        assertEquals(4f, entrance("", """"length": 6, "lands": 2""").isOver, 0.001f)
        assertEquals("nothing is left", 2.6f, entrance("", """"length": 3, "lands": 2""").isOver, 0.001f)
        assertEquals("but it has to be there", 2f, entrance("", """"length": 2, "lands": 2""").isOver, 0.001f)
    }

    @Test
    fun `things are only painted while they are there`() {
        val found = entrance("""{"mesh": 0, "at": $here, "paint": $plain, "when": [[0, 1], [2, 3]]}, {"mesh": 0, "at": $here, "paint": $plain}""")
        assertEquals(listOf(setOf(0, 1), setOf(1), setOf(0, 1)), found.painted(0.5, 1.5, 2.5).map { it.keys })
    }

    @Test
    fun `particles are played from their start to their end`() {
        val found = entrance("""{"system": $system}, "at": $here, "paint": $plain, "plays": [1, 1.5, 1.8]}, {"system": $system}, "mesh": 0, "at": $here, "paint": $plain, "plays": [1, null, null]}""")
        val painted = found.painted(0.9, 1.5, 1.9, 2.5)
        assertEquals("squares at once, and meshes one by one", listOf(mapOf(), mapOf(0 to 3, 1 to 3), mapOf(1 to 3), mapOf()), painted)
    }

    @Test
    fun `particles start others, and leave ribbons behind`() {
        val trail = """"trail": {"life": 0.5, "width": 1, "color": [1, 1, 1, 1], "fades": [1, 1, 1, 1]}, "speed": 5"""
        val found =
            entrance(
                """{"system": $system, $trail}, "at": $here, "paint": $plain, "when": [], "plays": [0, null, null], "subs": [{"system": 2, "dies": true}]},
                {"follows": 0, "at": $here, "paint": $plain}, {"system": $system}, "at": $here, "paint": $plain}""",
            )
        val (early, late) = found.painted(0.5, 1.5)
        assertFalse("only its ribbons are to be seen", 0 in early)
        assertTrue("$early", early.getValue(1) > 10)
        assertEquals("three for each of three", 9, late[2])
    }

    @Test
    fun `it says how the board and the camera move with it`() {
        val found = entrance("", """"length": 5, "lands": 2, "shake": [[0, 0], [1, 0.5]], "shade": [[0, 1, 1, 1], [2, 0, 0, 1]]""")
        assertEquals(listOf(0.25f), found.shake?.at(0.5)?.toList())
        assertEquals(listOf(0.5f, 0.5f, 1f), found.shade?.at(1.0)?.toList())
    }
}
