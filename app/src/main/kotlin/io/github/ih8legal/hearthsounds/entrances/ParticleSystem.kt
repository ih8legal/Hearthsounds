package io.github.ih8legal.hearthsounds.entrances

import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonDecoder
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.float
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive

/** What tools/particles.py says about one of the game's particle systems. It explains everything in here. */
@Serializable
class ParticleSystem(
    val lasts: Float,
    val loops: Boolean = false,
    val delay: Span? = null,
    val pace: Float = 1f,
    val most: Int,
    val warm: Boolean = false,
    /** Its particles stay where they are when the system moves. */
    val world: Boolean = false,
    val scaling: Int = 0,
    val rate: Span? = null,
    val far: Span? = null,
    val bursts: List<Burst> = emptyList(),
    val shape: ParticleShape? = null,
    val life: Span,
    val speed: Span,
    val size: Axes,
    val turn: Axes? = null,
    val color: Colors,
    val gravity: Span? = null,
    val flips: Float = 0f,
    val grows: Axes? = null,
    val spins: Axes? = null,
    val fades: Colors? = null,
    val moves: ParticleMoves? = null,
    val pulls: ParticleMoves? = null,
    val brakes: ParticleBrakes? = null,
    val inherits: Inherits? = null,
    val noise: ParticleNoise? = null,
    val sheet: ParticleSheet? = null,
    val spinsBySpeed: SpinsBySpeed? = null,
    val trail: ParticleTrail? = null,
) {
    /** Only the place where a particle begins is as large as the system is made by what it is in. */
    val onlyShapeScales get() = scaling == 2
}

@Serializable
class Burst(
    val at: Float,
    val count: Span,
    /** 0 for no end. */
    val times: Int = 1,
    val every: Float = 0f,
    val likely: Float = 1f,
)

@Serializable
class ParticleShape(
    val type: Int,
    val angle: Float = 0f,
    val length: Float = 0f,
    val radius: Float = 1f,
    val thick: Float = 1f,
    val donut: Float = 0f,
    val arc: Float = 360f,
    val spread: Int = 0,
    val spreadSpeed: Span? = null,
    val place: List<Float> = listOf(0f, 0f, 0f),
    val turn: List<Float> = listOf(0f, 0f, 0f),
    val scale: List<Float> = listOf(1f, 1f, 1f),
    val random: Float = 0f,
    val outward: Float = 0f,
    val scatter: Float = 0f,
    /** Points on a mesh: where they are, and where they face. */
    val points: List<List<Float>>? = null,
)

/** A speed on top of the particle's own, or for forces how much faster it gets. */
@Serializable
class ParticleMoves(
    val x: Span? = null,
    val y: Span? = null,
    val z: Span? = null,
    val orbit: Axes? = null,
    val around: Axes? = null,
    val out: Span? = null,
    val times: Span? = null,
    val world: Boolean = false,
)

@Serializable
class ParticleBrakes(
    val damp: Float = 0f,
    val most: Span? = null,
    val x: Span? = null,
    val y: Span? = null,
    val z: Span? = null,
    val drag: Span? = null,
    val bySize: Boolean = false,
    val bySpeed: Boolean = false,
)

@Serializable
class Inherits(
    val share: Span,
    val always: Boolean = false,
)

@Serializable
class ParticleNoise(
    val strength: Span? = null,
    val x: Span? = null,
    val y: Span? = null,
    val z: Span? = null,
    val often: Float,
    val octaves: Int = 1,
    val weaker: Float = 0.5f,
    val denser: Float = 2f,
    val scrolls: Span? = null,
    val moves: Span? = null,
    val calm: Boolean = false,
)

@Serializable
class ParticleSheet(
    val across: Int,
    val down: Int,
    val frame: Span,
    val start: Span? = null,
    val cycles: Float = 1f,
    val row: Int? = null,
)

@Serializable
class SpinsBySpeed(
    val turn: Span,
    val from: Float,
    val to: Float,
)

/** The ribbons that particles leave behind. */
@Serializable
class ParticleTrail(
    /** There is only one ribbon, through all of them. */
    val ribbon: Boolean = false,
    /** The share of the particles that have one. */
    val ratio: Float = 1f,
    /** For how much of a particle's life its ribbon stays where it was. */
    val life: Span,
    /** How far the places are from each other that it goes through. */
    val apart: Float = 0f,
    /** How its texture lies on it, see [Ribbon]. */
    val tiles: Int = 0,
    /** It is gone as soon as its particle is. */
    val dies: Boolean = false,
    /** It is as wide as its particle. */
    val bySize: Boolean = false,
    /** It has its particle's color. */
    val tinted: Boolean = false,
    /** What becomes of its color over the particle's life. */
    val fades: Colors,
    /** Its width and its color, from the particle to its other end. */
    val width: Span,
    val color: Colors,
)

@Serializable
class ParticleFace(
    val mode: Int,
    val align: Int = 0,
    val pivot: List<Float> = listOf(0f, 0f, 0f),
    val flip: List<Float> = listOf(0f, 0f, 0f),
    /** The most that it can take up of what the game shows. */
    val largest: Float = 0.5f,
    val stretch: List<Float> = listOf(0f, 2f),
)

/** Other particles that start at each particle of a system. */
@Serializable
class SubSystem(
    /** The number of the thing. */
    val system: Int,
    /** Only when the particle is over. */
    val dies: Boolean = false,
    /** What they get from it: 1 for its color, 2 for its size, 4 for its turn, or the sum. */
    val takes: Int = 0,
    val likely: Float = 1f,
)

/** A number that can be another one for each particle, and that can change as time goes by. */
@Serializable(SpanReader::class)
class Span internal constructor(
    private val times: FloatArray,
    private val low: FloatArray,
    private val high: FloatArray,
) {
    /**
     * @param share how much of the time is over, from 0 to 1
     * @param pick where a particle's own number is between the lowest and the highest, from 0 to 1
     */
    fun at(
        share: Float,
        pick: Float,
    ): Float {
        if (times.size == 1) return low[0] + (high[0] - low[0]) * pick
        val i = times.pieceAt(share)
        val x = times.wayAt(i, share)
        val from = low[i] + (high[i] - low[i]) * pick
        val to = low[i + 1] + (high[i + 1] - low[i + 1]) * pick
        return from + (to - from) * x
    }
}

/** The moment before a time. There is always one after it. */
private fun FloatArray.pieceAt(share: Float): Int {
    var i = 0
    while (i < size - 2 && this[i + 1] <= share) i++
    return i
}

private fun FloatArray.wayAt(
    i: Int,
    share: Float,
): Float {
    val wide = this[i + 1] - this[i]
    return if (wide <= 0f) (if (share >= this[i + 1]) 1f else 0f) else ((share - this[i]) / wide).coerceIn(0f, 1f)
}

/** One number for all three directions, or one for each. */
@Serializable(AxesReader::class)
class Axes internal constructor(
    val x: Span,
    val y: Span,
    val z: Span,
    val isOne: Boolean,
)

/** A color that can be another one for each particle, and that can change as time goes by: red, green, blue and alpha. */
@Serializable(ColorsReader::class)
class Colors internal constructor(
    private val times: FloatArray,
    private val low: List<FloatArray>,
    private val high: List<FloatArray>,
    /** Any of the colors in here, instead of one after the other. */
    private val isAny: Boolean,
) {
    fun at(
        share: Float,
        pick: Float,
        into: FloatArray,
    ) {
        val time = if (isAny) pick else share
        val i = if (times.size == 1) 0 else times.pieceAt(time)
        val next = if (times.size == 1) 0 else i + 1
        val x = if (times.size == 1) 0f else times.wayAt(i, time)
        for (c in 0 until 4) {
            val from = low[i][c] + (high[i][c] - low[i][c]) * pick
            val to = low[next][c] + (high[next][c] - low[next][c]) * pick
            into[c] = from + (to - from) * x
        }
    }
}

private val JsonArray.isList get() = firstOrNull() is JsonArray

private fun JsonArray.numbers() = FloatArray(size) { this[it].jsonPrimitive.float }

private fun span(json: JsonElement): Span {
    if (json !is JsonArray) return json.jsonPrimitive.float.let { Span(floatArrayOf(0f), floatArrayOf(it), floatArrayOf(it)) }
    if (!json.isList) return json.numbers().let { Span(floatArrayOf(0f), floatArrayOf(it[0]), floatArrayOf(it[1])) }
    val rows = json.map { it.jsonArray.numbers() }
    return Span(rows.map { it[0] }.toFloatArray(), rows.map { it[1] }.toFloatArray(), rows.map { it.last() }.toFloatArray())
}

/** The app only reads these, from one of several forms. */
abstract class Reader<T>(
    private val read: (JsonElement) -> T,
) : KSerializer<T> {
    override val descriptor: SerialDescriptor = String.serializer().descriptor

    override fun deserialize(decoder: Decoder): T = read((decoder as JsonDecoder).decodeJsonElement())

    override fun serialize(
        encoder: Encoder,
        value: T,
    ) = throw SerializationException("The app only reads these")
}

object SpanReader : Reader<Span>(::span)

object AxesReader : Reader<Axes>({ json ->
    if (json is JsonObject) {
        Axes(span(json.getValue("x")), span(json.getValue("y")), span(json.getValue("z")), isOne = false)
    } else {
        span(json).let { Axes(it, it, it, isOne = true) }
    }
})

object ColorsReader : Reader<Colors>({ json ->
    val list = ((json as? JsonObject)?.getValue("any") ?: json).jsonArray
    if (list.isList) {
        val rows = list.map { it.jsonArray.numbers() }
        val low = rows.map { it.copyOfRange(1, 5) }
        Colors(rows.map { it[0] }.toFloatArray(), low, if (rows[0].size > 5) rows.map { it.copyOfRange(5, 9) } else low, json is JsonObject)
    } else {
        listOf(list.numbers()).let { Colors(floatArrayOf(0f), it, it, isAny = false) }
    }
})
