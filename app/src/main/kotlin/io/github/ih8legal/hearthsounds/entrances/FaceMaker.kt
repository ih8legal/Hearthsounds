package io.github.ih8legal.hearthsounds.entrances

import kotlin.math.sqrt

/** Turns particles into squares or meshes that lie on the board like they do in the game. We look straight down on it. */
internal class FaceMaker(
    private val face: ParticleFace,
    private val sheet: ParticleSheet?,
) {
    private val at = FloatArray(3)
    private val speed = FloatArray(3)
    private val color = FloatArray(4)
    private val turn = FloatArray(9)

    /** Which way is right, up and forward for a particle that isn't turned, as three columns. */
    private fun sides(cloud: ParticleCloud): FloatArray =
        when {
            face.mode == FLAT -> LYING
            face.mode == STANDING || face.align == WORLD -> STANDS
            face.align == LOCAL -> cloud.turned
            else -> LYING
        }

    /** Writes four corners for each particle, and says for how many. */
    fun squares(
        cloud: ParticleCloud,
        into: FloatArray,
    ): Int {
        val sides = sides(cloud)
        val largest = face.largest * SEEN
        val (across, down) = (sheet?.across ?: 1) to (sheet?.down ?: 1)
        var next = 0
        for (i in 0 until cloud.count) {
            cloud.placeOf(i, at)
            cloud.colorOf(i, color)
            val wide = (cloud.sizeOf(i, 0) * cloud.unit).coerceIn(-largest, largest)
            val high = (cloud.sizeOf(i, 1) * cloud.unit).coerceIn(-largest, largest)
            val (column, row) = cloud.pictureOf(i)
            val mirrored = cloud.isFlipped(i, 0, face.flip[0])
            val upsideDown = cloud.isFlipped(i, 1, face.flip[1])
            if (face.mode == STRETCHED) stretched(cloud, i, high) else turned(cloud, i, sides)
            for (corner in 0 until 4) {
                val u = corner and 1
                val v = corner shr 1
                val x = if (face.mode == STRETCHED) -u.toFloat() else (u - 0.5f + face.pivot[0]) * wide
                val y = if (face.mode == STRETCHED) (v - 0.5f) * wide else (v - 0.5f + face.pivot[1]) * high
                for (n in 0 until 3) into[next++] = at[n] + turn[n * 3] * x + turn[n * 3 + 1] * y
                into[next++] = (column + if (mirrored) 1 - u else u) / across.toFloat()
                into[next++] = 1 - (row + if (upsideDown) v else 1 - v) / down.toFloat()
                for (c in 0 until 4) into[next++] = color[c]
            }
        }
        return cloud.count
    }

    /** Puts the ways to the right and up into the first two columns of `turn`. */
    private fun turned(
        cloud: ParticleCloud,
        i: Int,
        sides: FloatArray,
    ) {
        // On a square, a turn goes like the hands of a clock.
        val own = turnOf(cloud.turnOf(i, 0), cloud.turnOf(i, 1), -cloud.turnOf(i, 2))
        combine(sides, own)
    }

    private fun combine(
        a: FloatArray,
        b: FloatArray,
    ) {
        for (row in 0 until 3) {
            for (column in 0 until 3) turn[row * 3 + column] = a[row * 3] * b[column] + a[row * 3 + 1] * b[column + 3] + a[row * 3 + 2] * b[column + 6]
        }
    }

    /** The same for a particle that is stretched along its way: its texture's left edge is where it is, and the right one is behind it. */
    private fun stretched(
        cloud: ParticleCloud,
        i: Int,
        high: Float,
    ) {
        cloud.speedOf(i, speed)
        val fast = sqrt(speed[0] * speed[0] + speed[2] * speed[2])
        val (x, z) = if (fast > Spot.TINY) speed[0] / fast to speed[2] / fast else 1f to 0f
        val long = high * face.stretch[1] + fast * face.stretch[0]
        turn.fill(0f)
        turn[0] = x * long
        turn[6] = z * long
        turn[1] = z
        turn[7] = -x
    }

    /** Puts the first three rows of the matrix for a particle's mesh into `into`. */
    fun place(
        cloud: ParticleCloud,
        i: Int,
        into: FloatArray,
    ) {
        cloud.placeOf(i, at)
        combine(sides(cloud), turnOf(cloud.turnOf(i, 0), cloud.turnOf(i, 1), cloud.turnOf(i, 2)))
        for (axis in 0 until 3) {
            val size = cloud.sizeOf(i, axis) * cloud.unit * if (cloud.isFlipped(i, axis, face.flip[axis])) -1 else 1
            for (n in 0 until 3) into[n * 4 + axis] = turn[n * 3 + axis] * size
        }
        for (n in 0 until 3) into[n * 4 + 3] = at[n]
    }

    private companion object {
        const val STRETCHED = 1
        const val FLAT = 2
        const val STANDING = 3
        const val WORLD = 1
        const val LOCAL = 2

        /** How much of the board the game shows from the bottom to the top. */
        const val SEEN = 20f
        val LYING = floatArrayOf(1f, 0f, 0f, 0f, 0f, -1f, 0f, 1f, 0f)
        val STANDS = floatArrayOf(1f, 0f, 0f, 0f, 1f, 0f, 0f, 0f, 1f)
    }
}
