package io.github.ih8legal.hearthsounds.entrances

import kotlin.math.max

/**
 * The places where something was a short time ago, with the newest one last. A ribbon goes through all of them.
 *
 * @param apart how far two of them have to be from each other
 */
internal class Trail(
    private val apart: Float,
) {
    private var spots = FloatArray(8 * WIDE)
    private var first = 0
    private var end = 0
    val count get() = end - first

    fun add(
        place: FloatArray,
        now: Float,
    ) {
        if (count > 0) {
            val last = (end - 1) * WIDE
            if (length(place[0] - spots[last], place[1] - spots[last + 1], place[2] - spots[last + 2]) < max(apart, LEAST)) return
        }
        if (end * WIDE == spots.size) {
            val target = if (first > end / 2) spots else FloatArray(spots.size * 2)
            spots.copyInto(target, 0, first * WIDE, end * WIDE)
            spots = target
            end -= first
            first = 0
        }
        place.copyInto(spots, end * WIDE, 0, 3)
        spots[end * WIDE + 3] = now
        end++
    }

    /** Forgets where it was before a time. The last one of those is moved to where it was at that time. */
    fun forget(before: Float) {
        while (count > 1 && spots[(first + 1) * WIDE + 3] <= before) first++
        if (count > 1 && spots[first * WIDE + 3] < before) {
            val (a, b) = first * WIDE to (first + 1) * WIDE
            val way = (before - spots[a + 3]) / (spots[b + 3] - spots[a + 3])
            for (n in 0 until 3) spots[a + n] += (spots[b + n] - spots[a + n]) * way
            spots[a + 3] = before
        } else if (count == 1 && spots[first * WIDE + 3] <= before) {
            first++
        }
    }

    /** Puts all places into a ribbon, the newest first. */
    fun into(ribbon: Ribbon) {
        for (i in end - 1 downTo first) ribbon.add(spots[i * WIDE], spots[i * WIDE + 1], spots[i * WIDE + 2])
    }

    private companion object {
        /** A place, and when it was there. */
        const val WIDE = 4
        const val LEAST = 0.02f
    }
}

/** Turns a row of places into squares, one behind the other. They face us, and we look straight down. */
internal class Ribbon(
    private val about: ParticleTrail,
) {
    private var spots = FloatArray(0)
    private var count = 0
    private val color = FloatArray(4)
    private val before = FloatArray(NEEDED)
    private val now = FloatArray(NEEDED)

    fun clear() {
        count = 0
    }

    fun add(
        x: Float,
        y: Float,
        z: Float,
    ) {
        val at = count * 3
        if (count > 0 && length(x - spots[at - 3], y - spots[at - 2], z - spots[at - 1]) < Spot.TINY) return
        if (at + 3 > spots.size) spots = spots.copyOf(max(48, spots.size * 2))
        spots[at] = x
        spots[at + 1] = y
        spots[at + 2] = z
        count++
    }

    /** How many squares [paint] makes of it. */
    val squares get() = max(count - 1, 0)

    /**
     * Writes the squares behind the ones that are there, and gives how many there are then.
     *
     * @param pick see [Span.at]
     * @param wide how wide it is where its own width is 1
     * @param tone a color to multiply its own ones with
     */
    fun paint(
        into: FloatArray,
        squares: Int,
        pick: Float,
        wide: Float,
        tone: FloatArray,
    ): Int {
        if (count < 2) return squares
        var long = 0f
        for (i in 1 until count) long += far(i)
        var gone = 0f
        var next = squares * 4 * EntrancePainter.CORNER
        for (i in 0 until count) {
            if (i > 0) gone += far(i)
            now.copyInto(before)
            edge(i, gone, gone / long, pick, wide, tone)
            if (i == 0) continue
            for (corner in 0 until 4) {
                val from = if (corner and 1 == 0) before else now
                val side = (corner shr 1) * 3
                for (n in 0 until 3) into[next++] = from[side + n]
                into[next++] = from[U]
                into[next++] = (corner shr 1).toFloat()
                for (c in 0 until 4) into[next++] = from[RED + c]
            }
        }
        return squares + count - 1
    }

    private fun far(i: Int) = length(spots[i * 3] - spots[i * 3 - 3], spots[i * 3 + 1] - spots[i * 3 - 2], spots[i * 3 + 2] - spots[i * 3 - 1])

    /** Puts both sides of the ribbon at one of its places into `now`, and what they look like. */
    private fun edge(
        i: Int,
        gone: Float,
        share: Float,
        pick: Float,
        wide: Float,
        tone: FloatArray,
    ) {
        val (a, b) = max(i - 1, 0) * 3 to minOf(i + 1, count - 1) * 3
        val x = spots[b] - spots[a]
        val z = spots[b + 2] - spots[a + 2]
        val half = about.width.at(share, pick) * wide / 2 / max(length(x, 0f, z), Spot.TINY)
        for (side in 0 until 2) {
            val way = if (side == 0) -half else half
            now[side * 3] = spots[i * 3] + z * way
            now[side * 3 + 1] = spots[i * 3 + 1]
            now[side * 3 + 2] = spots[i * 3 + 2] - x * way
        }
        now[U] =
            when (about.tiles) {
                TILED -> gone
                FOR_EACH -> i / (count - 1f)
                EACH -> i.toFloat()
                else -> share
            }
        about.color.at(share, pick, color)
        for (c in 0 until 4) now[RED + c] = color[c] * tone[c]
    }

    private companion object {
        // What is needed to know of both sides: two places, how far along the texture they are, and a color.
        const val U = 6
        const val RED = 7
        const val NEEDED = 11

        // How the texture goes along the ribbon. Without one of these it is there once.
        const val TILED = 1
        const val FOR_EACH = 2
        const val EACH = 3
    }
}
