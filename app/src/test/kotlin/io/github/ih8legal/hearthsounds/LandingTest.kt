package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.landing.Dust
import io.github.ih8legal.hearthsounds.landing.Flight
import io.github.ih8legal.hearthsounds.landing.Landing
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.random.Random

class LandingTest {
    private fun List<Flight>.neighbors(fits: (Flight, Flight) -> Boolean) = zipWithNext().all { (a, b) -> fits(a, b) }

    /** A hundred steps of a flight, from its start to its end. */
    private fun steps(
        seconds: Float,
        at: (Float) -> Flight,
    ) = List(101) { at(seconds * it / 100) }

    private fun Flight.all() = listOf(way, height, pitch, roll)

    private val rise = steps(Flight.RISES, Flight::rise)
    private val fall = steps(Flight.FALLS, Flight::fall)

    @Test
    fun `expensive minions land harder`() {
        assertEquals(
            listOf(Landing.LIGHT, Landing.LIGHT, Landing.LIGHT, Landing.MEDIUM, Landing.MEDIUM, Landing.HEAVY, Landing.HEAVY),
            listOf(null, 0, 3, 4, 6, 7, 25).map { Landing.of("MINION", it) },
        )
    }

    @Test
    fun `what isn't put on the board doesn't land`() {
        assertEquals(Landing.LIGHT, Landing.of("LOCATION", 2))
        assertEquals(listOf(null, null, null), listOf("SPELL", "WEAPON", "HERO").map { Landing.of(it, 9) })
    }

    @Test
    fun `a card rises on its way and comes down fast`() {
        assertEquals(Flight.START.all(), rise.first().all())
        assertEquals(listOf(1f, 3.057f, 10f, 0f), rise.last().all())
        assertTrue(rise.neighbors { a, b -> b.way >= a.way && b.height >= a.height })
        assertEquals(rise.last().all(), fall.first().all())
        assertEquals(Flight.END.all(), fall.last().all())
        assertTrue(fall.neighbors { a, b -> b.height < a.height })
        // Most of its fall takes place in the last tenth of a second.
        assertTrue(Flight.fall(Flight.FALLS - 0.1f).height > 2)
        assertEquals(Flight.END.all(), Flight.fall(9f).all())
    }

    @Test
    fun `while it waits it hangs in the air, and it falls from there`() {
        val hang = steps(Flight.HANGS, Flight::hang)
        assertEquals(rise.last().all(), hang.first().all())
        assertTrue(hang.neighbors { a, b -> abs(a.height - b.height) < 0.01f })
        assertTrue(hang.all { it.height in 2.7f..3.1f })
        for (hung in listOf(0f, 0.4f, Flight.HANGS)) {
            assertEquals(Flight.hang(hung).all(), Flight.fall(0f, hung).all())
            assertEquals(Flight.END.all(), Flight.fall(Flight.FALLS, hung).all())
        }
    }

    @Test
    fun `a card that doesn't land only goes to its place`() {
        val glide = steps(Flight.GLIDES, Flight::glide)
        assertEquals(Flight.START.all(), glide.first().all())
        assertEquals(Flight.END.all(), glide.last().all())
        assertTrue(glide.neighbors { a, b -> b.way >= a.way && abs(a.height - b.height) < 0.05f })
        assertTrue(glide.all { it.height in 0f..1f && it.pitch == 0f && it.roll == 0f })
    }

    @Test
    fun `it comes down with its lower edge first`() {
        val steepest = fall.indexOf(fall.maxBy { it.pitch })
        assertEquals(94, steepest)
        assertEquals(49f, fall[steepest].pitch, 0.5f)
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
