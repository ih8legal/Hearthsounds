package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.art.ArtTrim
import org.junit.Assert.assertEquals
import org.junit.Test

class ArtTrimTest {
    private val white = 0xFFFFFFFF.toInt()
    private val red = 0xFF802020.toInt()

    @Test
    fun `white bars at the sides are cut, with one line for the soft edge`() {
        val b = ArtTrim.bounds(512, 512) { x, _ -> if (x in 74 until 442) red else white }
        assertEquals(ArtTrim.Bounds(75, 0, 441, 512), b)
    }

    @Test
    fun `art without bars is left alone`() {
        assertEquals(ArtTrim.Bounds(0, 0, 512, 512), ArtTrim.bounds(512, 512) { _, _ -> red })
    }

    @Test
    fun `a mostly white picture is left alone`() {
        val b = ArtTrim.bounds(100, 100) { x, y -> if (x in 45..55 && y in 45..55) red else white }
        assertEquals(ArtTrim.Bounds(0, 0, 100, 100), b)
    }

    @Test
    fun `see-through edges count as bars`() {
        val b = ArtTrim.bounds(100, 100) { _, y -> if (y < 10) 0 else red }
        assertEquals(ArtTrim.Bounds(0, 11, 100, 100), b)
    }
}
