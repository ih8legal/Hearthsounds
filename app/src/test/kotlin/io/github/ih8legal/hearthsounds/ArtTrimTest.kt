package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.art.ArtTrim
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ArtTrimTest {
    private val size = 512
    private val whole = ArtTrim.Bounds(0, 0, size, size)
    private val white = 0xFFFFFFFF.toInt()

    /** A picture that changes everywhere, like real art. */
    private fun art(
        x: Int,
        y: Int,
    ) = 0xFF000000.toInt() or (60 + (x * 7 + y * 3) % 120 shl 16) or (40 + (x * 5 + y * 11) % 90 shl 8) or (x * 3 + y) % 70

    private fun bounds(pixel: (Int, Int) -> Int) = ArtTrim.bounds(size, size, pixel = pixel)

    /** The cut may go a little into the picture but must never leave any bar. */
    private fun assertInside(
        left: Int,
        top: Int,
        right: Int,
        bottom: Int,
        found: ArtTrim.Bounds,
    ) {
        val message = "$found for $left, $top, $right, $bottom"
        assertTrue(message, found.left in left..left + SLACK && found.top in top..top + SLACK)
        assertTrue(message, found.right in right - SLACK..right && found.bottom in bottom - SLACK..bottom)
    }

    @Test
    fun `bars at the sides are cut in every usual color`() {
        val bars = listOf(white, 0xFFB2B2B2.toInt(), 0xFFC5C6C5.toInt(), 0xFF000000.toInt(), 0xFF231F1B.toInt(), 0xFF7A1208.toInt())
        for (bar in bars) assertInside(74, 0, 442, size, bounds { x, y -> if (x in 74 until 442) art(x, y) else bar })
    }

    @Test
    fun `bars above and below are cut`() {
        assertInside(0, 50, size, 460, bounds { x, y -> if (y in 50 until 460) art(x, y) else white })
    }

    @Test
    fun `a frame is cut on all sides`() {
        val found = bounds { x, y -> if (x in 14 until 498 && y in 14 until 500) art(x, y) else white }
        assertInside(14, 14, 498, 500, found)
    }

    @Test
    fun `see-through edges count as bars`() {
        assertInside(0, 40, size, size, bounds { x, y -> if (y < 40) 0 else art(x, y) })
    }

    @Test
    fun `ragged edges are cut down to the clean part`() {
        val found = bounds { x, y -> if (y >= (if (x in 150 until 350) 10 else 60)) art(x, y) else white }
        assertInside(0, 60, size, size, found)
    }

    @Test
    fun `art without bars is left alone`() {
        assertEquals(whole, bounds(::art))
    }

    @Test
    fun `white inside the picture is left alone`() {
        assertEquals(whole, bounds { x, y -> if (x in 100..400 && y in 100..400) white else art(x, y) })
    }

    @Test
    fun `a flat colored corner on its own is left alone`() {
        assertEquals(whole, bounds { x, y -> if (x < 200 && y < 200) 0xFF3060A0.toInt() else art(x, y) })
    }

    @Test
    fun `a mostly flat picture is left alone`() {
        assertEquals(whole, bounds { x, y -> if (x in 230..280 && y in 230..280) art(x, y) else white })
    }

    @Test
    fun `a tiny picture works too`() {
        val found = ArtTrim.bounds(48, 48) { x, y -> if (x in 7 until 41) art(x * 10, y * 10) else white }
        assertTrue("$found", found.left in 7..9 && found.right in 39..41)
    }

    private companion object {
        const val SLACK = 12
    }
}
