package io.github.ih8legal.hearthsounds.models

import io.github.ih8legal.hearthsounds.art.Look
import io.github.ih8legal.hearthsounds.art.TextureSource
import io.github.ih8legal.hearthsounds.cards.Mesh
import io.github.ih8legal.hearthsounds.data.GameFile
import io.github.ih8legal.hearthsounds.data.GamePlace
import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonDecoder
import kotlinx.serialization.json.float
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonPrimitive

/**
 * How the game draws the scenes on diamond cards, and where Blizzard's servers keep the meshes and textures for that.
 * Made by tools/diamond_models.py, which explains what is in here together with tools/model_paints.py.
 */
@Serializable
class ModelList(
    override val servers: List<String>,
    override val files: List<GameFile>,
    override val pieces: List<List<Int>>,
    override val textures: List<List<Int>>,
    override val meshes: List<ModelMesh>,
    private val models: List<Model>,
    /** Which model each card has. */
    private val cards: Map<String, Int>,
) : ModelParts {
    fun model(card: String): Model? = cards[card]?.let(models::get)
}

/** Where Blizzard's servers keep the meshes and textures for something that is painted live. */
interface ModelParts {
    val servers: List<String>
    val files: List<GameFile>
    val pieces: List<List<Int>>
    val textures: List<List<Int>>
    val meshes: List<ModelMesh>

    fun texture(number: Int): TextureSource = TextureSource(files, textures[number])

    fun mesh(number: Int): ModelMesh = meshes[number]

    /** Where to fetch a piece of the game's files that has meshes in it. */
    fun piece(number: Int): GamePlace = GamePlace(files[pieces[number].first()], pieces[number].drop(1))
}

/** A small scene with a figure that moves. Its times are in seconds. */
@Serializable
class Model(
    /** After this, everything has happened. */
    val length: Float,
    /** The part of it that usually comes again once it is over, from and to. */
    val idle: List<Float>? = null,
    /** What its picture shows: the middle, to the right and up, and how wide and high it is. */
    val view: List<Float>,
    /** What its picture is filled with before anything is painted. It is see-through, but gets into edges and glows. */
    val clear: List<Float> = listOf(0f, 0f, 0f),
    /** The texture with what is behind it. Without one, it covers everything there. */
    val backdrop: Int? = null,
    /** The mesh that its picture is painted on, if it isn't the one of the card's frame. */
    val plane: Int? = null,
    /** The same for what is behind it. */
    val wall: Int? = null,
    val recordings: List<Recording>,
    /** What to paint, the first things first. */
    val things: List<ModelThing>,
) {
    val textures: Set<Int> get() = things.flatMapTo(mutableSetOf()) { it.paint.textures } + recordings.map { it.texture }

    val meshes: Set<Int> get() = things.mapTo(mutableSetOf()) { it.mesh }
}

/** A texture that holds where all points of a mesh are in every few frames. */
@Serializable
class Recording(
    val texture: Int,
    val points: Int,
    val frames: Int,
    /** How many frames there are in a second. */
    private val rate: Float,
    /** After how many it starts again. That is a bit later than the last one. */
    private val span: Float,
) {
    /** The frame at a moment, the next one, and how far it is on the way there. */
    fun at(moment: Double): Triple<Int, Int, Float> {
        val now = (moment * rate).mod(span.toDouble())
        val frame = now.toInt().coerceAtMost(frames - 1)
        val lasts = if (frame < frames - 1) 1.0 else (span - frame).coerceAtLeast(0.001f).toDouble()
        return Triple(frame, (frame + 1) % frames, ((now - frame) / lasts).coerceAtMost(1.0).toFloat())
    }
}

/** One thing in the scene. */
@Serializable
class ModelThing(
    val mesh: Int,
    val piece: Int,
    /** The first three rows of the matrix for its place. */
    val at: Numbers,
    val paint: ModelPaint,
    /** How it goes over what is there, with Unity's numbers: source, destination, and the same for alpha. */
    val blend: List<Int>? = null,
    /** Which side can't be seen, with Unity's numbers. */
    val cull: Int = BACK,
    /** It can't hide what is painted later. */
    val flat: Boolean = false,
    /** From and to, if it isn't always there. */
    @SerialName("when") private val times: List<List<Float>>? = null,
    /** Its place has a time of its own, which starts again after so many seconds. */
    private val every: Float? = null,
    val recording: Int? = null,
) {
    fun isThere(moment: Double): Boolean = times?.any { (from, to) -> moment >= from && moment < to } ?: true

    /** @param seconds how long the scene has been shown */
    fun place(
        moment: Double,
        seconds: Double,
    ): FloatArray = at.at(if (every == null) moment else seconds.mod(every.toDouble()))

    companion object {
        const val FRONT = 1
        const val BACK = 2
    }
}

/**
 * What a thing is painted with. Only the steps that it has are there. tools/model_paints.py explains them, and
 * [ModelProgram] does them.
 */
@Serializable
class ModelPaint(
    /** It paints nothing, but nothing behind it can be painted after it. */
    val cuts: Boolean = false,
    /** It is the same as a golden card's art, and has nothing else but [part] and [solid]. */
    val look: Look? = null,
    val part: Numbers? = null,
    val main: PaintTexture? = null,
    val push: PaintTexture? = null,
    val effect: PaintTexture? = null,
    val fade: Numbers? = null,
    val with: PaintTexture? = null,
    val ramp: Map<String, Numbers>? = null,
    val color: Numbers? = null,
    val points: Boolean = false,
    val rim: Rim? = null,
    val glow: PaintTexture? = null,
    val mask: PaintTexture? = null,
    val window: Window? = null,
    /** It fades where it comes close to the board: how high it is gone, and how much higher all of it is there. */
    val sinks: Numbers? = null,
    val dissolve: Numbers? = null,
    val dissolvesWithSecond: Boolean = false,
    val light: Numbers? = null,
    val ready: Boolean = false,
    val mixed: Boolean = false,
    val bright: Boolean = false,
    val darkens: Boolean = false,
    val shades: Boolean = false,
    val shines: Boolean = false,
    val even: Boolean = false,
    val solid: Boolean = false,
) {
    /** The steps with a texture, by their names in the program. */
    val steps: Map<String, PaintTexture>
        get() =
            buildMap {
                for ((name, step) in listOf("main" to main, "push" to push, "effect" to effect, "with" to with, "glow" to glow, "mask" to mask)) {
                    if (step != null) put(name, step)
                }
                push?.mask?.let { put("pushMask", it) }
            }

    /** Every texture it takes to paint this. */
    val textures: Set<Int> get() = look?.textures ?: steps.values.flatMapTo(mutableSetOf()) { listOfNotNull(it.texture, it.flow) }
}

/** What the edges of a mesh look like, where it turns away from us. */
@Serializable
class Rim(
    val color: Numbers,
    val alpha: Numbers? = null,
    /** How much of it counts as an edge. */
    val width: Numbers? = null,
    /** If there is one, everything is multiplied with a color that goes from this one to the other. */
    val front: Numbers? = null,
    /** How it goes there. */
    val power: Numbers? = null,
    /** That color is added instead, as much as its alpha says. */
    val adds: Boolean = false,
)

/** Only what is in the middle of it can be seen. It can be moved over a mesh, so that one end appears first and goes first. */
@Serializable
class Window(
    /** How wide and high it is, and how far to the right and up. */
    val part: Numbers,
    val by: Numbers,
    /** How much of the mesh can be seen in each corner of its texture. */
    val corners: Numbers? = null,
)

/** A texture that a paint uses, and what for. */
@Serializable
class PaintTexture(
    val texture: Int,
    /** Which part of it: how wide and high, and how far to the right and up. */
    val part: Numbers,
    val second: Boolean = false,
    /** Right and up are swapped after that. */
    val swap: Boolean = false,
    val turn: Numbers? = null,
    val roll: Numbers? = null,
    val kind: Int = 0,
    val color: Numbers? = null,
    val by: Numbers? = null,
    val mask: PaintTexture? = null,
    val adds: Boolean = false,
    /** Its edge goes on, instead of repeating it. */
    val clamps: Boolean = false,
    val whole: Boolean = false,
    val fades: Boolean = false,
    val free: Boolean = false,
    /** It lies on the board instead of moving with the thing. */
    val global: Boolean = false,
    // Only effects have these.
    val size: Numbers? = null,
    val move: Numbers? = null,
    val how: Numbers? = null,
    val push: Numbers? = null,
    val share: String? = null,
    val flow: Int? = null,
    val flowSize: Numbers? = null,
    val flowMove: Numbers? = null,
)

/** Where the points and triangles of a scene's mesh are. */
@Serializable
class ModelMesh(
    private val points: List<Int>,
    private val corners: List<Int>,
    /** The first corner and how many, for each of its pieces. */
    private val pieces: List<List<Int>>,
    /** In the points' bytes, where the first one has its place, how many bytes a number has, and how far it is to the next. */
    val at: List<Int>,
    /** The same for its place on textures. */
    val uv: List<Int>? = null,
    val uv2: List<Int>? = null,
    val tint: List<Int>? = null,
    /** Which way it faces. */
    val normal: List<Int>? = null,
    /** Which point of a recording it is, as a share of all of them. */
    val number: List<Int>? = null,
    /** How much each of the bones moves it that hold it, and which ones these are. There is a fourth number: how many. */
    val weights: List<Int>? = null,
    val holders: List<Int>? = null,
) {
    val pointsPiece get() = points[0]
    val pointsStart get() = points[1]
    val pointsSize get() = points[2]

    val cornersPiece get() = corners[0]
    val cornersStart get() = corners[1]
    val cornerSize get() = corners[2]
    val cornerCount get() = pieces.maxOf { (first, count) -> first + count }

    /** Some things have more materials than their mesh has pieces. The game paints the last piece again for those. */
    fun piece(number: Int): List<Int> = pieces[number.coerceAtMost(pieces.lastIndex)]

    /** The same mesh in the way that a card's frame has them. */
    fun asMesh() = Mesh(listOf(points[0], points[1], points[3], at[2]), corners, pieces, uv = uv?.take(2), uv2 = uv2?.take(2))
}

/** Numbers that belong together. They stay the same, or go straight from one moment to the next. */
@Serializable(NumbersReader::class)
class Numbers(
    /** Each has its time first. If the numbers never change, there is one without a time. */
    private val moments: List<FloatArray>,
    private val change: Boolean,
) {
    fun at(moment: Double): FloatArray {
        val first = moments.first()
        if (!change) return first
        val after = moments.indexOfFirst { it[0] > moment }
        val (a, b) =
            when (after) {
                -1 -> moments.last().let { it to it }
                0 -> first to first
                else -> moments[after - 1] to moments[after]
            }
        val share = if (b[0] > a[0]) ((moment - a[0]) / (b[0] - a[0])).toFloat() else 0f
        return FloatArray(a.size - 1) { a[it + 1] + (b[it + 1] - a[it + 1]) * share }
    }
}

/** Reads a list of numbers, or a list of moments, which are lists of a time and numbers. */
object NumbersReader : KSerializer<Numbers> {
    override val descriptor: SerialDescriptor = String.serializer().descriptor

    override fun deserialize(decoder: Decoder): Numbers {
        val json = (decoder as JsonDecoder).decodeJsonElement().jsonArray

        fun numbers(list: JsonArray) = FloatArray(list.size) { list[it].jsonPrimitive.float }
        val changes = json.firstOrNull() is JsonArray
        return Numbers(if (changes) json.map { numbers(it.jsonArray) } else listOf(numbers(json)), changes)
    }

    override fun serialize(
        encoder: Encoder,
        value: Numbers,
    ) = throw SerializationException("The app only reads these")
}
