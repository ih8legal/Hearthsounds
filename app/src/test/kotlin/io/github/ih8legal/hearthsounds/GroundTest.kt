package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.landing.Ground
import org.junit.Assert.assertEquals
import org.junit.Test

class GroundTest {
    private fun grey(light: Int) = 0xff shl 24 or light * 0x010101

    /** How light the rows 100 to 400 of a board are after its halves have been moved together. */
    private fun joined(light: (row: Int) -> Int): List<Int> {
        val part = IntArray(300 * WIDTH) { grey(light(100 + it / WIDTH)) }
        val rows = Ground.withoutLine(part, WIDTH, top = 100).toList().chunked(WIDTH)
        val found = rows.map { it.first() and 0xff }
        assertEquals(found.map { row -> List(WIDTH) { grey(row) } }, rows)
        return found
    }

    @Test
    fun `the line between the halves of a board is gone`() {
        assertEquals(List(236) { 150 }, joined { if (it in 212 until 252) 0 else 150 })
    }

    @Test
    fun `one half turns into the other`() {
        val found = joined { if (it < 232) 100 else 200 }
        assertEquals(found.sorted(), found)
        assertEquals(List(88) { 100 }, found.take(88))
        assertEquals(List(124) { 200 }, found.drop(112))
        assertEquals(listOf(147, 153), found.subList(99, 101))
    }

    private companion object {
        const val WIDTH = 3
    }
}
