package io.github.ih8legal.hearthsounds.landing

import kotlin.math.roundToInt

/**
 * The ground for the cards on a board. Every board has a line across its middle, between the halves of the two players. In
 * the game, no card ever lies on it, so it is left out here.
 */
object Ground {
    /** The line is somewhere in these rows of a board that is 512 pixels high, with some scratches next to it. */
    private val LINE = 212 until 252

    /** Over so many rows, one half turns into the other. */
    private const val SOFT = 24

    /**
     * Moves the halves of a board together until the line between them is gone.
     *
     * @param colors the pixels of a part of a board, in red, green, blue and alpha, the highest row first
     * @param width of that part
     * @param top the row of the board that the part starts with
     * @return the same for a picture that isn't as high
     */
    fun withoutLine(
        colors: IntArray,
        width: Int,
        top: Int,
    ): IntArray {
        val end = LINE.first - top
        val closer = LINE.count() + SOFT
        return IntArray(colors.size - closer * width) { i ->
            val row = i / width
            when {
                row < end - SOFT -> colors[i]
                row >= end -> colors[i + closer * width]
                else -> mix(colors[i], colors[i + closer * width], smooth((row - end + SOFT + 0.5f) / SOFT))
            }
        }
    }

    private fun smooth(way: Float): Float = way * way * (3 - 2 * way)

    /** @param way 0 for all of [a], and 1 for all of [b] */
    private fun mix(
        a: Int,
        b: Int,
        way: Float,
    ): Int =
        listOf(0, 8, 16, 24).fold(0) { color, at ->
            val (from, to) = (a ushr at and 0xff) to (b ushr at and 0xff)
            color or ((from + (to - from) * way).roundToInt() shl at)
        }
}
