package io.github.ih8legal.hearthsounds.entrances

import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * A place that is taken apart: where it is, how it is turned, and how large it makes things. A matrix has its first three
 * rows, one after the other.
 */
internal class Spot(
    val matrix: FloatArray,
) {
    val x get() = matrix[3]
    val y get() = matrix[7]
    val z get() = matrix[11]

    /** How large it makes things to the right, up, and away. */
    val sizes = FloatArray(3) { length(matrix[it], matrix[it + 4], matrix[it + 8]) }
    val size = max(sizes[0], max(sizes[1], sizes[2]))

    /** Only the turn, as three rows of three. */
    val turn = FloatArray(9) { matrix[it / 3 * 4 + it % 3] / max(sizes[it % 3], TINY) }

    /** Puts what is in `v` from `at` on through the whole matrix. */
    fun place(
        v: FloatArray,
        at: Int = 0,
    ) = through(matrix, 4, v, at, 1f)

    /** Only turns it, and maybe makes it longer. */
    fun turn(
        v: FloatArray,
        at: Int = 0,
        times: Float = 1f,
    ) {
        through(turn, 3, v, at, 0f)
        for (i in at until at + 3) v[i] *= times
    }

    /** Undoes [turn]. */
    fun turnBack(
        v: FloatArray,
        at: Int = 0,
        times: Float = 1f,
    ) {
        val (a, b, c) = Triple(v[at], v[at + 1], v[at + 2])
        for (i in 0 until 3) v[at + i] = (turn[i] * a + turn[i + 3] * b + turn[i + 6] * c) * times
    }

    private fun through(
        m: FloatArray,
        wide: Int,
        v: FloatArray,
        at: Int,
        moves: Float,
    ) {
        val a = v[at]
        val b = v[at + 1]
        val c = v[at + 2]
        for (i in 0 until 3) v[at + i] = m[i * wide] * a + m[i * wide + 1] * b + m[i * wide + 2] * c + moves * m[(i * wide + 3) % m.size]
    }

    companion object {
        const val TINY = 1e-6f
    }
}

internal fun length(
    x: Float,
    y: Float,
    z: Float,
): Float = sqrt(x * x + y * y + z * z)

/** The three rows of a turn by three angles. Like in the game's engine it goes around z first, then x, then y. */
internal fun turnOf(
    x: Float,
    y: Float,
    z: Float,
    into: FloatArray = FloatArray(9),
): FloatArray {
    val (sx, cx) = sin(x) to cos(x)
    val (sy, cy) = sin(y) to cos(y)
    val (sz, cz) = sin(z) to cos(z)
    into[0] = cy * cz + sy * sx * sz
    into[1] = sy * sx * cz - cy * sz
    into[2] = sy * cx
    into[3] = cx * sz
    into[4] = cx * cz
    into[5] = -sx
    into[6] = cy * sx * sz - sy * cz
    into[7] = sy * sz + cy * sx * cz
    into[8] = cy * cx
    return into
}
