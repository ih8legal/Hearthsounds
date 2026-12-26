package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.landing.Dust
import io.github.ih8legal.hearthsounds.landing.Flight
import io.github.ih8legal.hearthsounds.landing.Landing
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.hypot
import kotlin.random.Random

class LandingTest {
    private val moments = List(101) { Flight.LASTS * it / 100 }.map(Flight::at)

    @Test
    fun `expensive cards land harder`() {
        assertEquals(
            listOf(Landing.LIGHT, Landing.LIGHT, Landing.LIGHT, Landing.MEDIUM, Landing.MEDIUM, Landing.HEAVY, Landing.HEAVY),
            listOf(null, 0, 3, 4, 6, 7, 25).map(Landing::of),
        )
    }

    @Test
    fun `a card rises on its way, hangs there and comes down fast`() {
        val (start, end) = moments.first() to moments.last()
        assertEquals(listOf(0f, 0f, 0f, 0f), with(start) { listOf(way, height, pitch, roll) })
        assertEquals(listOf(1f, 0f, 0f, 0f), with(end) { listOf(way, height, pitch, roll) })
        assertTrue(moments.zipWithNext().all { (a, b) -> b.way >= a.way })
        val top = moments.indexOf(moments.maxBy { it.height })
        assertTrue("$top", top in 50..60)
        assertEquals(3f, moments[top].height, 0.1f)
        assertTrue(moments.drop(top).zipWithNext().all { (a, b) -> b.height <= a.height })
        // It takes most of its fall in the last tenth of a second.
        assertTrue(Flight.at(Flight.LASTS - 0.1f).height > 2)
        assertEquals(end.height, Flight.at(9f).height)
    }

    @Test
    fun `it comes down with its lower edge first`() {
        val steepest = moments.indexOf(moments.maxBy { it.pitch })
        assertTrue("$steepest", steepest in 95..99)
        assertEquals(47f, moments[steepest].pitch, 3f)
        // Before that it doesn't do anything sudden.
        assertTrue(moments.take(steepest + 1).zipWithNext().all { (a, b) -> b.pitch - a.pitch in 0f..2f })
    }

    @Test
    fun `dust spreads from the edge of the card until nothing is left`() {
        for (landing in Landing.entries) {
            val dust = Dust(landing, Random(1))
            val first = dust.at(0f)
            assertEquals(landing.clouds, first.size)
            assertTrue(first.all { hypot(it.right / 0.85f, it.up / 1.3f) in 0.99f..1.01f && it.picture in 0..3 })
            val later = dust.at(landing.lasts.start / 2)
            assertEquals(landing.clouds, later.size)
            for ((a, b) in first zip later) {
                assertTrue("$landing", hypot(b.right, b.up) > hypot(a.right, a.up))
                assertTrue("$landing", b.size > a.size && b.alpha <= a.alpha && b.alpha in 0f..1f)
            }
            assertTrue(dust.lasts <= landing.lasts.endInclusive)
            assertTrue(dust.at(dust.lasts).isEmpty())
        }
    }
}
