package io.github.ih8legal.hearthsounds.art

import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder
import kotlinx.serialization.json.JsonDecoder
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.float
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.sin

/**
 * How the game draws a golden or signature version of a card's art: a picture with [layers] painted over it one after
 * the other, or, on older cards, with [effects] that are added up first. The layers and effects move. tools/art_looks.py
 * takes these numbers out of the game, and [LookShader] draws with them.
 *
 * Places on a texture go from 0 to 1, to the right and up. Textures are numbers in the set's list.
 */
@Serializable
class Look(
    val main: Int,
    /** Its red, green, blue and alpha say where on the picture layers and effects show. */
    val mask: Int? = null,
    val layers: List<Layer> = emptyList(),
    val effects: List<Effect> = emptyList(),
    /** If the third effect covers the picture instead of adding light. */
    private val covers: Int = 0,
    /** If the fourth effect adds light instead of covering the picture. */
    private val adds: Int = 0,
    /** How much the second effect multiplies the first, and the third the first two. */
    val mix: List<Float> = listOf(0f, 0f),
    /** Light that is added wherever there are effects. */
    val glow: Float = 0f,
    /** Which way effects push the picture. */
    val warp: List<Float> = listOf(1f, 1f),
) {
    val thirdCovers: Boolean get() = covers == 1
    val fourthAdds: Boolean get() = adds == 1

    /** Every texture it takes to draw this. */
    val textures: Set<Int>
        get() =
            (listOf(main, mask) + layers.flatMap { listOf(it.texture, it.flow) } + effects.flatMap { listOf(it.texture, it.flow) })
                .filterNotNullTo(mutableSetOf())
}

/** One layer. Without a [texture] there is nothing to see, but the next one may move along with it. */
@Serializable
class Layer(
    val texture: Int? = null,
    /** A texture that says which part of [texture] goes where, for things like water. */
    val flow: Int? = null,
    val color: List<Value> = values(1f, 1f, 1f, 1f),
    val mask: List<Value> = values(0f, 0f, 0f, 0f),
    /** Add, multiply, overlay, cover. */
    val blend: List<Value> = values(0f, 0f, 0f, 0f),
    /** How far it pushes the picture to the right and up, and the layers below it. */
    val push: List<Value> = values(0f, 0f, 0f, 0f),
    private val move: List<Value> = values(0f, 0f, 0f, 0f),
    private val turn: List<Value> = values(0f, 0f, 0.5f, 0.5f),
    private val size: List<Value> = values(1f, 1f, 0.5f, 0.5f),
    private val flowMove: List<Value> = values(0f, 0f, 0f, 0f),
    private val flowTurn: List<Value> = values(0f, 0f, 0.5f, 0.5f),
    private val flowSize: List<Value> = values(1f, 1f, 0.5f, 0.5f),
    /** How much of the last layer's movement this one takes over. */
    private val inherit: Float = 0f,
) {
    /** From a place on the picture to one on the layer. [last] is the same for the layer below. */
    fun place(
        seconds: Double,
        last: Affine,
    ): Affine {
        val start = if (inherit == 0f) Affine.NONE else Affine.NONE.towards(last, inherit)
        return start.then(moved(move, turn, size, seconds))
    }

    /** From what the flow map says to a place on the layer. */
    fun flowPlace(seconds: Double): Affine = moved(flowMove, flowTurn, flowSize, seconds)

    private fun moved(
        move: List<Value>,
        turn: List<Value>,
        size: List<Value>,
        seconds: Double,
    ): Affine {
        val (x, y, moreX, moreY) = move.at(seconds)
        val (angle, moreAngle, turnX, turnY) = turn.at(seconds)
        val (wide, high, sizeX, sizeY) = size.at(seconds)
        return Affine
            .turn(angle + moreAngle, turnX - x, turnY - y)
            .then(Affine.size(wide, high, sizeX - x, sizeY - y))
            .then(Affine.move(x + moreX, y + moreY))
    }
}

/** One effect of an older card. An empty one has nothing to see. */
@Serializable
class Effect(
    val texture: Int? = null,
    val flow: Int? = null,
    /** How much light it adds. If it covers the picture, its color, and in the last number how well it covers. */
    val color: List<Float> = listOf(0f, 0f, 0f, 0f),
    /** What the texture is taken from, if that isn't zero. */
    val invert: Float = 0f,
    val push: Float = 0f,
    private val size: List<Float> = listOf(1f, 1f),
    /** An angle, and the speed to the right and up. */
    private val scroll: List<Float> = listOf(0f, 0f, 0f),
    /** How fast it turns, and around what place. */
    private val turn: List<Float>? = null,
    /** An angle, where it starts, and its size. */
    private val flowAt: List<Float> = listOf(0f, 0f, 0f, 1f, 1f),
    /** How fast it swings, how far to the right and up, and around what place. */
    private val sway: List<Float> = listOf(0f, 0f, 0f, 0f, 0f),
    /** How strongly it pulses, how fast, how suddenly, and how far to the bright side. */
    private val pulse: List<Float>? = null,
) {
    /** From a place on the picture to one on the effect, or on its flow map if it has one. */
    fun place(seconds: Double): Affine {
        if (flow != null) {
            val (angle, x, y, wide, high) = flowAt
            return Affine.turn(angle, HALF, HALF).then(Affine.move(x, y)).then(Affine.size(wide, high, 0f, 0f))
        }
        val (x, y) = swayed(seconds)
        if (turn != null) {
            val (speed, turnX, turnY) = turn
            return Affine
                .move(-turnX, -turnY)
                .then(Affine.size(size[0], size[1], 0f, 0f))
                .then(Affine.turn((speed * seconds).toFloat() + x, 0f, 0f))
                .then(Affine.move(HALF, HALF))
        }
        val (angle, speedX, speedY) = scroll
        return Affine
            .turn(angle, HALF, HALF)
            .then(Affine.move((speedX * seconds).toFloat() + x, (speedY * seconds).toFloat() + y))
            .then(Affine.size(size[0], size[1], 0f, 0f))
    }

    /** From what the flow map says to a place on the effect. */
    fun flowPlace(seconds: Double): Affine {
        val (x, y) = swayed(seconds)
        return Affine
            .size(size[0], size[1], 0f, 0f)
            .then(Affine.move((scroll[1] * seconds).toFloat() + x, (scroll[2] * seconds).toFloat() + y))
    }

    /** How bright it is at a time, from 0 to 1. */
    fun strength(seconds: Double): Float {
        val (amount, speed, sudden, bright) = pulse ?: return 1f
        return 1 + amount * (((sin(seconds * speed).toFloat() + bright) * sudden).coerceIn(0f, 1f) - 1)
    }

    private fun swayed(seconds: Double): Pair<Float, Float> {
        val (speed, x, y, startX, startY) = sway
        val swing = sin(seconds * speed).toFloat()
        return swing * x + startX to swing * y + startY
    }
}

private const val HALF = 0.5f

/** Moves, turns and stretches places: x' = [ax] x + [bx] y + [cx] and y' = [ay] x + [by] y + [cy]. */
data class Affine(
    val ax: Float,
    val bx: Float,
    val cx: Float,
    val ay: Float,
    val by: Float,
    val cy: Float,
) {
    fun then(next: Affine) =
        Affine(
            next.ax * ax + next.bx * ay,
            next.ax * bx + next.bx * by,
            next.ax * cx + next.bx * cy + next.cx,
            next.ay * ax + next.by * ay,
            next.ay * bx + next.by * by,
            next.ay * cx + next.by * cy + next.cy,
        )

    /** Part of the way to another one: 0 is this one and 1 is the other. */
    fun towards(
        other: Affine,
        part: Float,
    ): Affine {
        fun mix(
            a: Float,
            b: Float,
        ) = a + (b - a) * part
        return Affine(
            mix(ax, other.ax),
            mix(bx, other.bx),
            mix(cx, other.cx),
            mix(ay, other.ay),
            mix(by, other.by),
            mix(cy, other.cy),
        )
    }

    companion object {
        val NONE = Affine(1f, 0f, 0f, 0f, 1f, 0f)
        val SWAPPED = Affine(0f, 1f, 0f, 1f, 0f, 0f)

        fun move(
            x: Float,
            y: Float,
        ) = Affine(1f, 0f, x, 0f, 1f, y)

        fun size(
            wide: Float,
            high: Float,
            aroundX: Float,
            aroundY: Float,
        ) = Affine(wide, 0f, aroundX - wide * aroundX, 0f, high, aroundY - high * aroundY)

        fun turn(
            angle: Float,
            aroundX: Float,
            aroundY: Float,
        ): Affine {
            val c = cos(angle)
            val s = sin(angle)
            return Affine(c, s, aroundX - c * aroundX - s * aroundY, -s, c, aroundY + s * aroundX - c * aroundY)
        }
    }
}

/** A number that may change with time. */
@Serializable(ValueReader::class)
fun interface Value {
    fun at(seconds: Double): Float
}

fun List<Value>.at(seconds: Double): FloatArray = FloatArray(size) { this[it].at(seconds) }

private fun values(vararg numbers: Float): List<Value> = numbers.map { Value { _ -> it } }

/** Follows a curve through points of four numbers: time, value, and the slope before and after it. Then it starts again. */
class Curve(
    private val points: FloatArray,
) : Value {
    private val last = points.size - POINT
    private val start = points[0].toDouble()
    private val length = points[last] - start

    override fun at(seconds: Double): Float {
        if (length <= 0) return points[1]
        val time = start + (seconds - start).mod(length)
        var i = 0
        while (i < last - POINT && time > points[i + POINT]) i += POINT
        val span = points[i + POINT] - points[i]
        val before = points[i + 1]
        val after = points[i + POINT + 1]
        val leaving = points[i + 3]
        val arriving = points[i + POINT + 2]
        if (span <= 0 || abs(leaving) >= JUMP || abs(arriving) >= JUMP) return before
        val s = ((time - points[i]) / span).toFloat()
        val s2 = s * s
        val s3 = s2 * s
        return (2 * s3 - 3 * s2 + 1) * before + (s3 - 2 * s2 + s) * span * leaving +
            (3 * s2 - 2 * s3) * after + (s3 - s2) * span * arriving
    }

    private companion object {
        const val POINT = 4

        /** tools/art_looks.py gives a curve that jumps this slope. */
        const val JUMP = 1e9f
    }
}

/** Wanders between two numbers, always in the same way for the same [seed]. */
class Wander(
    private val speed: Float,
    private val low: Float,
    private val high: Float,
    private val seed: Float,
) : Value {
    override fun at(seconds: Double): Float {
        val time = seconds * speed
        val step = floor(time)
        val part = (time - step).toFloat()
        val smooth = part * part * (3 - 2 * part)
        return low + (high - low) * (random(step) * (1 - smooth) + random(step + 1) * smooth)
    }

    private fun random(step: Double): Float = (sin(step * 127.1 + seed * 311.7) * 43758.5453).mod(1.0).toFloat()
}

/** Reads a plain number, or a list with a letter for how the number changes. See tools/art_looks.py. */
object ValueReader : KSerializer<Value> {
    override val descriptor: SerialDescriptor = String.serializer().descriptor

    override fun deserialize(decoder: Decoder): Value {
        val json = (decoder as JsonDecoder).decodeJsonElement()
        if (json is JsonPrimitive) return json.float.let { number -> Value { _ -> number } }
        val kind = json.jsonArray.first().jsonPrimitive.content
        val n = FloatArray(json.jsonArray.size - 1) { json.jsonArray[it + 1].jsonPrimitive.float }
        return when (kind) {
            "r" -> Value { seconds -> (n[0] + n[1] * seconds).toFloat() }
            "c" -> Curve(n)
            "n" -> Wander(n[0], n[1], n[2], n[3])
            else -> throw SerializationException("Unknown kind of movement: $kind")
        }
    }

    override fun serialize(
        encoder: Encoder,
        value: Value,
    ) = throw SerializationException("The app only reads these")
}
