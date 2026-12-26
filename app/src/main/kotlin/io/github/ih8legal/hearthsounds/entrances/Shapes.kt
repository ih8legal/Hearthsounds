package io.github.ih8legal.hearthsounds.entrances

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cbrt
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

private const val RADIANS = PI.toFloat() / 180

// Unity's numbers for the shapes.
private const val BALL = 0
private const val BALL_SHELL = 1
private const val HALF_BALL = 2
private const val HALF_BALL_SHELL = 3
private const val CONE = 4
private const val BOX = 5
private const val MESH = 6
private const val CONE_SHELL = 7
private const val DEEP_CONE = 8
private const val DEEP_CONE_SHELL = 9
private const val CIRCLE = 10
private const val CIRCLE_EDGE = 11
private const val EDGE = 12
private const val MESH_RENDERER = 13
private const val SKINNED_MESH = 14
private const val BOX_SHELL = 15
private const val BOX_EDGE = 16
private const val RING = 17
private const val FLAT_BOX = 18

private val SHELLS = setOf(BALL_SHELL, HALF_BALL_SHELL, CONE_SHELL, DEEP_CONE_SHELL, CIRCLE_EDGE)

// How the places around a circle are chosen.
private const val ONE_BY_ONE = 1
private const val BACK_AND_FORTH = 2
private const val EVENLY = 3

/** Says where the particles of a system begin, and which way they fly. */
internal class Beginnings(
    private val shape: ParticleShape?,
    private val random: Random,
) {
    private val turn = shape?.turn?.let { (x, y, z) -> turnOf(x * RADIANS, y * RADIANS, z * RADIANS) }

    /**
     * Puts the place and then the direction of a new particle into `out`, both as the system sees them.
     *
     * @param seconds how long the system has been running
     * @param share which one it is of those that begin together, from 0 to 1
     */
    fun next(
        seconds: Float,
        share: Float,
        out: FloatArray,
    ) {
        out.fill(0f)
        out[5] = 1f
        if (shape == null || turn == null) return
        begin(shape, seconds, share, out)
        if (shape.random > 0) towards(out, shape.random) { ball(it) }
        if (shape.outward > 0) towards(out, shape.outward) { into -> for (i in 0 until 3) into[i] = out[i] }
        if (shape.scatter > 0) {
            ball(extra)
            for (i in 0 until 3) out[i] += extra[i] * shape.scatter * random.nextFloat()
        }
        for (i in 0 until 3) out[i] *= shape.scale[i]
        rotate(out, 0)
        rotate(out, 3)
        for (i in 0 until 3) out[i] += shape.place[i]
    }

    private val extra = FloatArray(3)

    private fun rotate(
        v: FloatArray,
        at: Int,
    ) {
        val m = turn ?: return
        val (a, b, c) = Triple(v[at], v[at + 1], v[at + 2])
        for (i in 0 until 3) v[at + i] = m[i * 3] * a + m[i * 3 + 1] * b + m[i * 3 + 2] * c
    }

    /** Lets a particle fly a bit more in another direction. */
    private fun towards(
        out: FloatArray,
        much: Float,
        other: (FloatArray) -> Unit,
    ) {
        other(extra)
        extra.toUnit(0)
        for (i in 0 until 3) out[3 + i] += (extra[i] - out[3 + i]) * much
        out.toUnit(3)
    }

    private fun ball(into: FloatArray) {
        val up = random.nextFloat() * 2 - 1
        val angle = random.nextFloat() * 2 * PI.toFloat()
        val wide = sqrt(1 - up * up)
        into[0] = cos(angle) * wide
        into[1] = sin(angle) * wide
        into[2] = up
    }

    private fun begin(
        shape: ParticleShape,
        seconds: Float,
        share: Float,
        out: FloatArray,
    ) {
        val type = shape.type
        val thick = if (type in SHELLS) 0f else shape.thick
        val inner = 1 - thick
        val angle = around(shape, seconds, share)
        when (type) {
            BALL, BALL_SHELL, HALF_BALL, HALF_BALL_SHELL -> {
                ball(out)
                if (type == HALF_BALL || type == HALF_BALL_SHELL) out[2] = abs(out[2])
                if (shape.arc < 360) {
                    val wide = sqrt(out[0] * out[0] + out[1] * out[1])
                    out[0] = cos(angle) * wide
                    out[1] = sin(angle) * wide
                }
                for (i in 0 until 3) out[3 + i] = out[i]
                val far = shape.radius * cbrt(between(inner * inner * inner, 1f))
                for (i in 0 until 3) out[i] *= far
            }
            CONE, CONE_SHELL, DEEP_CONE, DEEP_CONE_SHELL -> {
                val far = sqrt(between(inner * inner, 1f))
                val opens = shape.angle * RADIANS * far
                out[3] = cos(angle) * sin(opens)
                out[4] = sin(angle) * sin(opens)
                out[5] = cos(opens)
                out[0] = cos(angle) * far * shape.radius
                out[1] = sin(angle) * far * shape.radius
                if (type == DEEP_CONE || type == DEEP_CONE_SHELL) {
                    val deep = random.nextFloat() * shape.length
                    for (i in 0 until 3) out[i] += out[3 + i] * deep
                }
            }
            CIRCLE, CIRCLE_EDGE -> {
                val far = sqrt(between(inner * inner, 1f)) * shape.radius
                out[3] = cos(angle)
                out[4] = sin(angle)
                out[5] = 0f
                out[0] = out[3] * far
                out[1] = out[4] * far
            }
            RING -> {
                val own = random.nextFloat() * 2 * PI.toFloat()
                val far = sqrt(between(inner * inner, 1f)) * shape.donut
                out[3] = cos(angle) * cos(own)
                out[4] = sin(angle) * cos(own)
                out[5] = sin(own)
                out[0] = cos(angle) * shape.radius + out[3] * far
                out[1] = sin(angle) * shape.radius + out[4] * far
                out[2] = out[5] * far
            }
            EDGE -> {
                out[0] = (random.nextFloat() * 2 - 1) * shape.radius
                out[4] = 1f
                out[5] = 0f
            }
            BOX, FLAT_BOX, BOX_SHELL, BOX_EDGE -> {
                for (i in 0 until if (type == FLAT_BOX) 2 else 3) out[i] = random.nextFloat() - 0.5f
                val first = random.nextInt(3)
                // At a side, one of the three is as far out as it gets, and at an edge two are.
                if (type == BOX_SHELL || type == BOX_EDGE) out[first] = side()
                if (type == BOX_EDGE) out[(first + 1) % 3] = side()
            }
            MESH, MESH_RENDERER, SKINNED_MESH -> {
                val point = shape.points?.takeIf { it.isNotEmpty() }?.random(random)
                if (point == null) ball(out) else for (i in 0 until 6) out[i] = point[i]
            }
        }
    }

    private fun side() = if (random.nextBoolean()) 0.5f else -0.5f

    private fun between(
        from: Float,
        to: Float,
    ) = from + (to - from) * random.nextFloat()

    private fun around(
        shape: ParticleShape,
        seconds: Float,
        share: Float,
    ): Float {
        val turns = seconds * (shape.spreadSpeed?.at(0f, 0.5f) ?: 1f)
        val at =
            when (shape.spread) {
                ONE_BY_ONE -> turns.mod(1f)
                BACK_AND_FORTH -> 1 - abs(turns.mod(2f) - 1)
                EVENLY -> share
                else -> random.nextFloat()
            }
        return at * shape.arc * RADIANS
    }
}

internal fun FloatArray.toUnit(at: Int) {
    val long = length(this[at], this[at + 1], this[at + 2])
    if (long > Spot.TINY) for (i in at until at + 3) this[i] /= long
}
