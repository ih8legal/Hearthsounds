package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.entrances.Axes
import io.github.ih8legal.hearthsounds.entrances.Beginnings
import io.github.ih8legal.hearthsounds.entrances.Colors
import io.github.ih8legal.hearthsounds.entrances.EntrancePainter
import io.github.ih8legal.hearthsounds.entrances.FaceMaker
import io.github.ih8legal.hearthsounds.entrances.ParticleCloud
import io.github.ih8legal.hearthsounds.entrances.ParticleFace
import io.github.ih8legal.hearthsounds.entrances.ParticleShape
import io.github.ih8legal.hearthsounds.entrances.ParticleSystem
import io.github.ih8legal.hearthsounds.entrances.Span
import io.github.ih8legal.hearthsounds.entrances.Spot
import io.github.ih8legal.hearthsounds.entrances.SubSystem
import io.github.ih8legal.hearthsounds.entrances.smoothNoise
import io.github.ih8legal.hearthsounds.entrances.turnOf
import kotlinx.serialization.json.Json
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.random.Random

/** The game's particles, which fly about when its best minions come into play. */
class ParticlesTest {
    /** Particles that stay where they begin, for ten seconds. */
    private fun system(more: String = "") =
        Json.decodeFromString<ParticleSystem>("""{"lasts": 1, "most": 1000, "life": 10, "speed": 0, "size": 1, "color": [1, 1, 1, 1]${if (more.isEmpty()) "" else ", $more"}}""")

    /** The same with other numbers. JSON takes the last one of a name. */
    private fun cloud(
        more: String,
        stops: Double? = null,
        starts: Double? = 0.0,
        place: (Double) -> FloatArray = { HERE },
    ) = ParticleCloud(system(more), place, starts, stops, Random(1))

    private fun ParticleCloud.places() = List(count) { i -> FloatArray(3).also { placeOf(i, it) }.toList() }

    private fun at(
        x: Float,
        y: Float = 0f,
        z: Float = 0f,
        size: Float = 1f,
    ) = floatArrayOf(size, 0f, 0f, x, 0f, size, 0f, y, 0f, 0f, size, z)

    private fun assertClose(
        expected: List<Float>,
        found: List<Float>,
        off: Float = 0.01f,
        what: String = "",
    ) = assertArrayEquals(what, expected.toFloatArray(), found.toFloatArray(), off)

    @Test
    fun `numbers come in several forms`() {
        fun span(text: String) = Json.decodeFromString<Span>(text)
        assertEquals(listOf(3f, 3f), listOf(0f to 0f, 1f to 1f).map { (share, pick) -> span("3").at(share, pick) })
        assertEquals(listOf(2f, 3f, 4f), listOf(0f, 0.5f, 1f).map { span("[2, 4]").at(0.7f, it) })
        assertEquals(listOf(0f, 5f, 10f, 10f), listOf(0f, 0.25f, 0.5f, 2f).map { span("[[0, 0], [0.5, 10], [1, 10]]").at(it, 0f) })
        assertEquals(listOf(1f, 2f, 3f), listOf(0f, 0.5f, 1f).map { span("[[0, 0, 2], [1, 2, 4]]").at(it, 0.5f) })
        val axes = Json.decodeFromString<Axes>("""{"x": 1, "y": [2, 4], "z": 3}""")
        assertEquals(listOf(1f, 3f, 3f), listOf(axes.x, axes.y, axes.z).map { it.at(0f, 0.5f) })
        assertTrue(Json.decodeFromString<Axes>("5").isOne && !axes.isOne)
    }

    @Test
    fun `colors go from one to the next, or are any of them`() {
        fun color(
            text: String,
            share: Float,
            pick: Float,
        ) = FloatArray(4).also { Json.decodeFromString<Colors>(text).at(share, pick, it) }.toList()
        assertEquals(listOf(1f, 2f, 3f, 4f), color("[1, 2, 3, 4]", 0.3f, 0.6f))
        assertEquals(listOf(0.5f, 0f, 0f, 1f), color("[[0, 0, 0, 0, 1], [1, 1, 0, 0, 1]]", 0.5f, 0f))
        assertEquals(listOf(0.5f, 0f, 0f, 1f), color("""{"any": [[0, 0, 0, 0, 1], [1, 1, 0, 0, 1]]}""", 0f, 0.5f))
        assertEquals(listOf(0.5f, 0f, 0f, 1f), color("[[0, 0, 0, 0, 1, 1, 0, 0, 1]]", 0f, 0.5f))
    }

    @Test
    fun `a rate makes so many particles in a second, and stops when the system is over`() {
        val cloud = cloud(""""rate": 20""")
        cloud.go(0.5)
        assertEquals(10, cloud.count)
        cloud.go(3.0)
        assertEquals(20, cloud.count)
        assertEquals(60, cloud(""""rate": 20, "loops": true""").apply { go(3.0) }.count)
        assertEquals("the machine has stopped it", 30, cloud(""""rate": 20, "loops": true""", stops = 1.5).apply { go(3.0) }.count)
        assertEquals("there can't be more", 25, cloud(""""rate": 20, "loops": true, "most": 25""").apply { go(3.0) }.count)
    }

    @Test
    fun `it can begin later, and go on as if it had been there for a while`() {
        val late = cloud(""""rate": 20, "loops": true, "delay": 1""", starts = 2.0)
        assertEquals(listOf(0, 0, 10), listOf(1.0, 3.0, 3.5).map { late.apply { go(it) }.count })
        val warm = cloud(""""rate": 20, "loops": true, "warm": true, "life": 0.5""", starts = 2.0)
        assertTrue("${warm.count}", warm.count in 9..11)
    }

    @Test
    fun `bursts come all at once, and again if they are told to`() {
        val cloud = cloud(""""bursts": [{"at": 0.2, "count": 5, "times": 3, "every": 0.1}, {"at": 0.9, "count": 1}]""")
        assertEquals(listOf(0, 5, 10, 15, 16, 16), listOf(0.19, 0.25, 0.35, 0.5, 0.95, 3.0).map { cloud.apply { go(it) }.count })
        val again = cloud(""""loops": true, "bursts": [{"at": 0, "count": 2}]""")
        assertEquals(listOf(2, 4, 6), listOf(0.5, 1.5, 2.5).map { again.apply { go(it) }.count })
        assertEquals("some don't come", 0, cloud(""""bursts": [{"at": 0, "count": 5, "likely": 0}]""").apply { go(0.5) }.count)
    }

    @Test
    fun `they fly on, fall, and are gone after their time`() {
        val flying = cloud(""""speed": 2, "bursts": [{"at": 0, "count": 1}]""").apply { go(1.0) }
        assertClose(listOf(0f, 0f, 2f), flying.places().single(), 0.05f)
        val falling = cloud(""""gravity": 1, "bursts": [{"at": 0, "count": 1}]""").apply { go(1.0) }
        assertClose(listOf(0f, -4.9f, 0f), falling.places().single(), 0.2f)
        val short = cloud(""""life": 0.5, "bursts": [{"at": 0, "count": 3}]""")
        assertEquals(listOf(3, 0), listOf(0.45, 0.55).map { short.apply { go(it) }.count })
    }

    @Test
    fun `only the ones that belong to the world stay behind when their system moves`() {
        val moving = { time: Double -> at(x = time.toFloat() * 10) }
        val burst = """"bursts": [{"at": 0, "count": 1}]"""
        assertClose(listOf(10f, 0f, 0f), cloud(burst, place = moving).apply { go(1.0) }.places().single(), 0.2f)
        assertClose(listOf(0f, 0f, 0f), cloud("$burst, \"world\": true", place = moving).apply { go(1.0) }.places().single(), 0.2f)
        // Each begins where the system was at that time, so there are no gaps.
        val row = cloud(""""rate": 100, "world": true""", place = moving).apply { go(1.0) }.places().map { it[0] }.sorted()
        assertTrue("$row", row.zipWithNext().all { (a, b) -> b - a < 0.35f } && row.last() > 9)
        val far = cloud(""""far": 3, "world": true""", place = moving).apply { go(1.0) }
        assertTrue("three for each unit, not ${far.count}", far.count in 28..30)
    }

    @Test
    fun `a larger system makes everything larger`() {
        val burst = """"speed": 1, "bursts": [{"at": 0, "count": 1}]"""
        val large = cloud(burst, place = { at(0f, size = 3f) }).apply { go(1.0) }
        assertClose(listOf(0f, 0f, 3f), large.places().single(), 0.1f)
        assertEquals(3f, large.unit, 0f)
        val shape = cloud("$burst, \"scaling\": 2", place = { at(0f, size = 3f) }).apply { go(1.0) }
        assertClose(listOf(0f, 0f, 1f), shape.places().single(), 0.1f)
        assertEquals(1f, shape.unit, 0f)
    }

    @Test
    fun `other forces change where they go`() {
        val burst = """"bursts": [{"at": 0, "count": 1}]"""
        fun after(more: String) = cloud("$burst, $more").apply { go(1.0) }.places().single()
        assertClose(listOf(4f, 0f, 0f), after(""""moves": {"x": 4}"""), 0.1f)
        assertClose(listOf(0f, 2f, 0f), after(""""pulls": {"y": 4}"""), 0.1f)
        // A quarter of a turn around the middle of the system
        assertClose(listOf(0f, 1f, 0f), after(""""shape": {"type": 10, "radius": 1, "thick": 0, "arc": 0, "spread": 3}, "moves": {"orbit": {"x": 0, "y": 0, "z": ${PI / 2}}}"""), 0.05f)
        val slowed = after(""""speed": 10, "brakes": {"damp": 0.5, "most": 1}""")
        assertTrue("$slowed", slowed[2] in 1f..2.5f)
        val dragged = after(""""speed": 10, "brakes": {"drag": 20}""")
        assertClose(listOf(0f, 0f, 2.5f), dragged, 0.1f)
        val pushed = cloud(""""rate": 50, "noise": {"strength": 2, "often": 0.7}""").apply { go(1.0) }.places()
        assertTrue("$pushed", pushed.any { abs(it[0]) + abs(it[1]) + abs(it[2]) > 0.05f })
    }

    @Test
    fun `size, color and turn change while they are there`() {
        val cloud = cloud(""""life": 2, "size": 3, "bursts": [{"at": 0, "count": 1}], "grows": [[0, 0], [1, 1]], "fades": [[0, 1, 1, 1, 1], [1, 1, 0, 1, 0]], "turn": 1, "spins": 2""")
        cloud.go(1.0)
        assertEquals(1.5f, cloud.sizeOf(0, 0), 0.05f)
        assertClose(listOf(1f, 0.5f, 1f, 0.5f), FloatArray(4).also { cloud.colorOf(0, it) }.toList(), 0.02f)
        assertEquals(3f, cloud.turnOf(0, 2), 0.05f)
    }

    @Test
    fun `it shows the pictures on its texture one after the other`() {
        val cloud = cloud(""""life": 1, "bursts": [{"at": 0, "count": 1}], "sheet": {"across": 2, "down": 2, "frame": [[0, 0], [1, 1]]}""")
        val seen = listOf(0.1, 0.3, 0.6, 0.9).map { cloud.apply { go(it) }.pictureOf(0) }
        assertEquals(listOf(0 to 0, 1 to 0, 0 to 1, 1 to 1), seen)
    }

    @Test
    fun `others start where a particle flies, or where it is over`() {
        val sparks = """"bursts": [{"at": 0, "count": 4}], "world": true"""
        val main = cloud(""""speed": 10, "life": 0.5, "color": [1, 0, 0, 1], "bursts": [{"at": 0, "count": 1}]""")
        val last = cloud(sparks, starts = null)
        val behind = cloud(""""rate": 20, "world": true""", starts = null)
        main.subs = listOf(SubSystem(1, dies = true, takes = 1) to last, SubSystem(2) to behind)
        main.go(0.4)
        assertEquals(0, last.count)
        assertTrue("${behind.places()}", behind.count in 7..9 && behind.places().zipWithNext().all { (a, b) -> b[2] > a[2] })
        main.go(1.0)
        assertEquals(4, last.count)
        last.places().forEach { assertClose(listOf(0f, 0f, 5f), it, 0.3f) }
        assertClose(listOf(1f, 0f, 0f, 1f), FloatArray(4).also { last.colorOf(0, it) }.toList())
    }

    @Test
    fun `a ribbon goes through the places where its particle was`() {
        val trail = """"trail": {"life": 0.05, "width": [[0, 1], [1, 0]], "color": [1, 1, 1, 1], "fades": [1, 1, 1, 1]}"""
        val cloud = cloud(""""speed": 10, "world": true, "bursts": [{"at": 0, "count": 1}], $trail""").apply { go(0.8) }
        var corners = FloatArray(0)
        val count = cloud.ribbons { squares -> FloatArray(squares * 4 * EntrancePainter.CORNER).also { corners = it } }
        assertTrue("$count", count > 10)
        val rows = corners.toList().chunked(EntrancePainter.CORNER).take(count * 4)
        // It has gone for eight units, but only stays for half a second, a twentieth of the particle's ten.
        assertEquals(listOf(8f, 3f), listOf(rows.maxOf { it[2] }, rows.minOf { it[2] }).map { Math.round(it * 5) / 5f })
        assertEquals("as wide as it says at the particle", 1f, abs(rows[2][0] - rows[0][0]), 0.01f)
        assertEquals("and a point at the other end", 0f, rows.last()[0] - rows[rows.lastIndex - 2][0], 0.01f)
        assertEquals(listOf(0f, 1f), listOf(rows.first()[3], rows.last()[3]))
    }

    @Test
    fun `squares lie on the board or stand on it`() {
        fun corners(
            face: ParticleFace,
            more: String = "",
        ): List<List<Float>> {
            val cloud = cloud(""""size": {"x": 2, "y": 1, "z": 1}, "bursts": [{"at": 0, "count": 1}]$more""").apply { go(0.1) }
            val into = FloatArray(4 * EntrancePainter.CORNER)
            assertEquals(1, FaceMaker(face, system("\"rate\": 1$more").sheet).squares(cloud, into))
            return into.toList().chunked(EntrancePainter.CORNER)
        }

        fun List<List<Float>>.wide() = (0..2).map { n -> maxOf { it[n] } - minOf { it[n] } }
        assertClose(listOf(2f, 0f, 1f), corners(ParticleFace(mode = 0)).wide())
        assertClose(listOf(2f, 1f, 0f), corners(ParticleFace(mode = 3)).wide())
        assertClose(listOf(2f, 0f, 2f), corners(ParticleFace(mode = 1), """, "speed": 1""").wide(), what = "stretched along its way")
        assertClose(listOf(1f, 0f, 1f), corners(ParticleFace(mode = 0, largest = 0.05f)).wide(), what = "no larger than the game allows")
        val picture = corners(ParticleFace(mode = 0), """, "sheet": {"across": 4, "down": 2, "frame": 0}""")
        assertClose(listOf(0.25f, 0.5f), listOf(3, 4).map { n -> picture.maxOf { it[n] } - picture.minOf { it[n] } })
    }

    @Test
    fun `particles begin where their shape says`() {
        fun begins(
            shape: ParticleShape,
            times: Int = 200,
        ): List<List<Float>> {
            val beginnings = Beginnings(shape, Random(2))
            return List(times) { i -> FloatArray(6).also { beginnings.next(i / 10f, i / times.toFloat(), it) }.toList() }
        }

        fun List<Float>.far() = hypot(hypot(this[0], this[1]), this[2])
        assertTrue(begins(ParticleShape(0, radius = 2f)).all { it.far() <= 2.001f })
        assertTrue(begins(ParticleShape(0, radius = 2f, thick = 0f)).all { abs(it.far() - 2) < 0.01f })
        assertTrue("half a ball", begins(ParticleShape(2)).all { it[2] >= 0 })
        assertTrue("a cone opens", begins(ParticleShape(4, angle = 30f, radius = 0.01f)).all { it[5] >= 0.866f })
        assertTrue("a box", begins(ParticleShape(5, scale = listOf(4f, 2f, 0f))).all { abs(it[0]) <= 2 && abs(it[1]) <= 1 && it[2] == 0f && it[5] == 1f })
        assertTrue("a circle flies apart", begins(ParticleShape(10, thick = 0f)).all { abs(it[0] - it[3]) < 0.01f && it[5] == 0f })
        assertTrue("on the points of a mesh", begins(ParticleShape(6, points = listOf(listOf(1f, 2f, 3f, 0f, 1f, 0f)))).all { it == listOf(1f, 2f, 3f, 0f, 1f, 0f) })
        val turned = begins(ParticleShape(5, scale = listOf(0f, 0f, 0f), turn = listOf(-90f, 0f, 0f), place = listOf(0f, 5f, 0f)), times = 1).single()
        assertClose(listOf(0f, 5f, 0f, 0f, 1f, 0f), turned)
        val around = begins(ParticleShape(11, spread = 3), times = 4)
        assertClose(listOf(1f, 0f, -1f, 0f), around.map { it[0] })
    }

    @Test
    fun `a place can be taken apart and undone`() {
        val turn = turnOf(0.3f, 1f, -0.4f)
        val spot = Spot(FloatArray(12) { if (it % 4 == 3) it.toFloat() else turn[it / 4 * 3 + it % 4] * 2 })
        assertEquals(2f, spot.size, 0.001f)
        val there = floatArrayOf(1f, 2f, 3f)
        spot.turn(there)
        spot.turnBack(there)
        assertArrayEquals(floatArrayOf(1f, 2f, 3f), there, 0.001f)
    }

    @Test
    fun `noise has no jumps`() {
        val row = List(1000) { smoothNoise(it / 100f, 0.5f, -3.2f) }
        assertTrue(row.zipWithNext().all { (a, b) -> abs(a - b) < 0.05f })
        assertTrue(row.all { it in -1f..1f } && row.max() - row.min() > 0.5f)
    }

    private companion object {
        val HERE = floatArrayOf(1f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0f, 0f, 1f, 0f)
    }
}
