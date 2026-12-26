package io.github.ih8legal.hearthsounds.landing

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.sin
import kotlin.random.Random

/**
 * How hard a card lands on its page. Like in the game that goes by what it costs. The numbers are the game's own for a
 * minion that comes into play, but the dust starts at the edge of the whole card and stays closer, because a phone has
 * less room than the game's board. Lengths are in the game's unit, see CardBox.
 */
enum class Landing(
    /** How many clouds of dust it stirs up. */
    val clouds: Int,
    /** For how many seconds they can be seen. */
    val lasts: ClosedFloatingPointRange<Float>,
    /** How dense they are. */
    val dense: ClosedFloatingPointRange<Float>,
    /** For what part of their time they stay like that before they fade. */
    val stays: Float,
    /** How large they get, and with what part of that they start. */
    val size: ClosedFloatingPointRange<Float>,
    val starts: Float,
    /** How far they are thrown, and how many seconds it takes until most of that is done. */
    val thrown: ClosedFloatingPointRange<Float>,
    val slows: Float,
    /** How far they drift after that. */
    val drifts: ClosedFloatingPointRange<Float>,
    /** How far the page shakes, in dp, and for how many seconds. */
    val shake: Float,
    val shakes: Float,
) {
    LIGHT(50, 1f..1.5f, 0.52f..1f, 0f, 1.5f..3f, 0.22f, 0.07f..0.28f, 0.035f, 0.35f..0.67f, 0f, 0f),
    MEDIUM(45, 0.33f..1.33f, 0.31f..1f, 0.28f, 2f..4f, 0.46f, 0.1f..0.4f, 0.025f, 0.5f..0.96f, 2.5f, 0.25f),
    HEAVY(60, 2f..2.8f, 1f..1f, 0f, 2f..5.5f, 0.25f, 1.5f..1.5f, 0.55f, 0f..0f, 10f, 0.4f),
    ;

    companion object {
        fun of(cost: Int?): Landing =
            when (cost ?: 0) {
                in Int.MIN_VALUE..3 -> LIGHT
                in 4..6 -> MEDIUM
                else -> HEAVY
            }
    }
}

/** The dust around a card that has just landed. */
class Dust(
    landing: Landing,
    random: Random = Random,
) {
    private val clouds = List(landing.clouds) { Cloud(landing, random) }

    /** After so many seconds nothing is left of it. */
    val lasts: Float = clouds.maxOf { it.lasts }

    fun at(seconds: Float): List<Puff> = clouds.mapNotNull { it.at(seconds) }
}

/**
 * What a cloud of dust looks like at a moment.
 *
 * @property right from the middle of the card, like [up]
 * @property turn in degrees
 * @property picture which of the four pictures of clouds it is
 */
class Puff(
    val right: Float,
    val up: Float,
    val size: Float,
    val turn: Float,
    val alpha: Float,
    val picture: Int,
)

private class Cloud(
    private val landing: Landing,
    random: Random,
) {
    private val angle = random.nextFloat() * 2 * PI.toFloat()
    private val size = random.of(landing.size)
    private val dense = random.of(landing.dense)
    private val thrown = random.of(landing.thrown)
    private val drifts = random.of(landing.drifts)
    private val picture = random.nextInt(PICTURES)
    val lasts = random.of(landing.lasts)

    fun at(seconds: Float): Puff? {
        val share = seconds / lasts
        if (share !in 0f..<1f) return null
        val way = thrown * (1 - exp(-seconds / landing.slows)) + drifts * share
        val fades = ((share - landing.stays) / (1 - landing.stays)).coerceIn(0f, 1f)
        val grown = share * share * (3 - 2 * share)
        return Puff(
            right = cos(angle) * (EDGE_RIGHT + way),
            up = sin(angle) * (EDGE_UP + way),
            size = size * (landing.starts + (1 - landing.starts) * grown),
            turn = TURNS * seconds,
            alpha = dense * (1 - fades),
            picture = picture,
        )
    }

    private companion object {
        const val PICTURES = 4
        const val TURNS = 45f

        /** A bit inside the edge of a card. */
        const val EDGE_RIGHT = 0.85f
        const val EDGE_UP = 1.3f
    }
}

private fun Random.of(range: ClosedFloatingPointRange<Float>): Float = range.start + nextFloat() * (range.endInclusive - range.start)

/**
 * Where a card is on its way to its page.
 *
 * @property way 0 where it starts, and 1 when it is above the place where it lands
 * @property height above the page, in the game's unit
 * @property pitch how far its upper edge is lifted, in degrees
 * @property roll the same for its left edge
 */
class Flight(
    val way: Float,
    val height: Float,
    val pitch: Float,
    val roll: Float,
) {
    companion object {
        /** So many seconds it takes until the card is above its place. */
        private const val RISES = 0.3f
        private const val FALLS = 0.233f
        const val LASTS = RISES + FALLS

        /** The game's own numbers for a minion that falls onto the board: seconds, and height with how it changes. */
        private val HEIGHTS = listOf(floatArrayOf(0f, 3.057f, -1.613f), floatArrayOf(0.217f, 0.702f, -26.5f), floatArrayOf(FALLS, 0f, -42.1f))

        /** The same for how it tilts: its lower edge comes first, and then it slams down flat. */
        private val PITCHES = listOf(0f to 0f, RISES to 10f, RISES + 0.08f to 27f, RISES + 0.219f to 49f, LASTS to 0f)
        private val ROLLS = listOf(0f to 0f, RISES + 0.08f to 0f, RISES + 0.205f to 12f, LASTS to 0f)

        fun at(seconds: Float): Flight {
            if (seconds >= LASTS) return Flight(way = 1f, height = 0f, pitch = 0f, roll = 0f)
            val now = seconds.coerceAtLeast(0f)
            val risen = (now / RISES).coerceAtMost(1f)
            val eased = risen * risen * (3 - 2 * risen)
            return Flight(
                way = eased,
                height = if (now < RISES) HEIGHTS.first()[1] * sin(risen * PI.toFloat() / 2) else fall(now - RISES),
                pitch = straight(PITCHES, now),
                roll = straight(ROLLS, now),
            )
        }

        private fun fall(seconds: Float): Float {
            val i = HEIGHTS.indexOfLast { it[0] <= seconds }.coerceAtMost(HEIGHTS.lastIndex - 1)
            val (from, a, leaves) = HEIGHTS[i]
            val (to, b, arrives) = HEIGHTS[i + 1]
            val long = to - from
            val u = (seconds - from) / long
            val rest = 1 - u
            return a * (1 + 2 * u) * rest * rest + leaves * long * u * rest * rest + b * u * u * (3 - 2 * u) - arrives * long * u * u * rest
        }

        private fun straight(
            keys: List<Pair<Float, Float>>,
            now: Float,
        ): Float {
            val i = keys.indexOfLast { it.first <= now }.coerceAtMost(keys.lastIndex - 1)
            val (from, a) = keys[i]
            val (to, b) = keys[i + 1]
            return a + (b - a) * (now - from) / (to - from)
        }
    }
}
