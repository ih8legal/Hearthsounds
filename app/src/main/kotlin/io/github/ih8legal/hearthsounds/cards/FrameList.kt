package io.github.ih8legal.hearthsounds.cards

import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.art.TextureSource
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingList
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.GameFile
import io.github.ih8legal.hearthsounds.data.GamePlace
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import java.io.IOException

/**
 * How the game draws whole cards, and where Blizzard's servers keep the textures, meshes and fonts for that. Made by
 * tools/game_frames.py, which explains what is in here together with tools/card_frames.py.
 */
@Serializable
class FrameList(
    val servers: List<String>,
    private val files: List<GameFile>,
    private val pieces: List<List<Int>>,
    private val textures: List<List<Int>>,
    private val meshes: List<Mesh>,
    private val fonts: List<List<Float>>,
    private val frames: Map<String, Map<String, Frame>>,
    /** For each kind of card and each class: its texture, and the one for cards with two classes. */
    private val classes: Map<String, Map<String, List<Int>>>,
    /** Each faction's banner and icon. */
    private val factions: Map<String, List<TexturePart>>,
    private val runes: Map<String, TexturePart>,
    /** By rarity: the part of the texture with the gems, and the color of its light. */
    private val gems: Map<String, List<List<Float>>>,
    /** The color of each class's ribbon on golden and diamond cards. */
    private val ribbons: Map<String, List<Float>>,
    private val cards: Map<String, CardLook>,
    /** The numbers of the textures with what a minion leaves on the board when it lands: clouds of dust, and glowing cracks. */
    val dust: Int? = null,
    val cracks: Int? = null,
    /** The textures of the game's boards, by the card set that each of them came with. "" has the first one. */
    private val boards: Map<String, Int> = emptyMap(),
) {
    fun board(set: String): Int? = boards[set] ?: boards[""]

    fun look(card: String): CardLook = cards[card] ?: CardLook()

    fun texture(number: Int): TextureSource = TextureSource(files, textures[number])

    fun mesh(number: Int): Mesh = meshes[number]

    fun font(number: Int): GameFont = GameFont(fonts[number])

    /** Where to fetch a piece of the game's files that has meshes or fonts in it. */
    fun piece(number: Int): GamePlace = GamePlace(files[pieces[number].first()], pieces[number].drop(1))

    fun frame(
        kind: String,
        version: ArtVersion,
    ): Frame {
        val name = version.code.ifEmpty { "normal" }
        return frames[kind]?.get(name) ?: throw IOException("The list doesn't say how to draw a $name $kind")
    }

    /** What to paint for a card. The first things come first. */
    fun layers(
        face: CardFace,
        version: ArtVersion,
    ): List<CardLayer> {
        val isDiamond = version == ArtVersion.DIAMOND
        val has = if (isDiamond) face.has + CardFace.MODEL else face.has
        val parts = frame(face.kind, version).parts.filter { has.containsAll(it.only) }
        // A diamond card has a scene in the place of its art.
        return parts.filterNot { isDiamond && PartUse.ART in it.use }.map { layer(it, face) }
    }

    private fun layer(
        part: FramePart,
        face: CardFace,
    ): CardLayer {
        val (first, second) = part.textures + null
        val layer =
            CardLayer(
                mesh = part.mesh,
                piece = part.piece,
                at = part.at,
                paint = part.paint,
                first = first?.texture ?: CardLayer.NOTHING,
                firstPart = first?.part ?: ALL,
                second = second?.texture ?: CardLayer.NOTHING,
                secondPart = second?.part ?: ALL,
                color = part.colors.getOrElse(0) { WHITE },
                secondColor = part.colors.getOrElse(1) { WHITE },
                split = part.split,
            )
        return part.use.fold(layer) { made, use -> made.with(use, face) }
    }

    /** Puts in what the card itself has in this place. */
    private fun CardLayer.with(
        use: PartUse,
        face: CardFace,
    ): CardLayer =
        when (use) {
            PartUse.ART -> copy(first = CardLayer.ART)
            PartUse.MODEL -> copy(first = CardLayer.MODEL)
            PartUse.BACKDROP -> copy(first = CardLayer.BACKDROP)
            PartUse.CLASS -> {
                val own = classes.getValue(face.kind)
                val two = face.classes.size == 2
                val (left, right) = listOf(face.classes.first(), face.classes.last()).map { own.getValue(it)[if (two) 1 else 0] }
                copy(first = left, right = right.takeIf { two })
            }
            PartUse.CLASS_COLOR -> {
                val (left, right) = listOf(face.classes.first(), face.classes.last()).map { ribbons.getValue(it) + 1f }
                copy(color = left, secondColor = right)
            }
            PartUse.MARK ->
                if (face.mark != null) {
                    copy(second = face.mark)
                } else {
                    copy(second = CardLayer.NOTHING, secondColor = secondColor.take(3) + 0f)
                }
            PartUse.GEM -> {
                val (place, light) = gems[face.rarity] ?: gems.getValue("COMMON")
                copy(firstPart = place, color = light)
            }
            PartUse.RUNE_1, PartUse.RUNE_2, PartUse.RUNE_3 -> with(runes.getValue(face.runes[use.ordinal - PartUse.RUNE_1.ordinal]))
            PartUse.FACTION_BANNER -> with(factions.getValue(checkNotNull(face.faction))[0])
            PartUse.FACTION_ICON -> with(factions.getValue(checkNotNull(face.faction))[1])
        }

    private fun CardLayer.with(texture: TexturePart) = copy(first = texture.texture, firstPart = texture.part)
}

/** The one that belongs to a card list. */
suspend fun DrawingLists<FrameList>.of(index: CardIndex): DrawingList<FrameList> = get("frames", index.frames, index.schema)

private val ALL = listOf(1f, 1f, 0f, 0f)
private val WHITE = listOf(1f, 1f, 1f, 1f)

/** What the game has on file about how one card looks. */
@Serializable
class CardLook(
    /** The texture with the icon of its set. */
    val mark: Int? = null,
    val traits: List<String> = emptyList(),
)

/** The texture's number, and which part of it: how wide and high, and how far to the right and up. */
@Serializable
@JvmInline
value class TexturePart(
    private val numbers: List<Float>,
) {
    val texture: Int get() = numbers[0].toInt()
    val part: List<Float> get() = numbers.subList(1, 5)
}

/** Where a mesh's points and triangles are. */
@Serializable
class Mesh(
    private val points: List<Int>,
    private val corners: List<Int>,
    /** The first corner and how many, for each of its pieces. */
    private val pieces: List<List<Int>>,
    /** Where in a point its place on the first texture is, and how many bytes each number has. */
    val uv: List<Int>? = null,
    val uv2: List<Int>? = null,
) {
    val pointsPiece get() = points[0]
    val pointsStart get() = points[1]
    val pointCount get() = points[2]
    val pointSize get() = points[3]

    val cornersPiece get() = corners[0]
    val cornersStart get() = corners[1]
    val cornerSize get() = corners[2]
    val cornerCount get() = pieces.maxOf { (first, count) -> first + count }

    /** Some things have more materials than their mesh has pieces. The game paints the last piece again for those. */
    fun piece(number: Int): List<Int> = pieces[number.coerceAtMost(pieces.lastIndex)]
}

/** Where a font is, and how it stands on a line. */
class GameFont(
    private val numbers: List<Float>,
) {
    val piece get() = numbers[0].toInt()
    val start get() = numbers[1].toInt()
    val size get() = numbers[2].toInt()

    /** The height of a line, compared with the size of the letters. */
    val high get() = numbers[3]

    /** How far below the top of a line the letters stand. */
    val up get() = numbers[4]
}

@Serializable
class Frame(
    val parts: List<FramePart>,
    val texts: Map<String, FrameText>,
)

@Serializable
class FramePart(
    val mesh: Int,
    val piece: Int,
    val at: List<Float>,
    val paint: PartPaint,
    val textures: List<TexturePart?>,
    val colors: List<List<Float>>,
    val only: List<String> = emptyList(),
    val use: List<PartUse> = emptyList(),
    val split: Float = 0f,
)

/** How a part's textures and colors make the picture. CardPainter goes by these numbers too. */
@Serializable
enum class PartPaint {
    @SerialName("plain")
    PLAIN,

    @SerialName("bare")
    BARE,

    @SerialName("two")
    TWO,

    @SerialName("tint")
    TINT,

    @SerialName("gem")
    GEM,

    @SerialName("shadow")
    SHADOW,

    @SerialName("stain")
    STAIN,

    @SerialName("clear")
    CLEAR,

    @SerialName("add")
    ADD,
}

/** What the card itself puts in place of a part's texture or color. */
@Serializable
enum class PartUse {
    @SerialName("art")
    ART,

    @SerialName("model")
    MODEL,

    @SerialName("backdrop")
    BACKDROP,

    @SerialName("class")
    CLASS,

    @SerialName("class color")
    CLASS_COLOR,

    @SerialName("mark")
    MARK,

    @SerialName("gem")
    GEM,

    @SerialName("rune 1")
    RUNE_1,

    @SerialName("rune 2")
    RUNE_2,

    @SerialName("rune 3")
    RUNE_3,

    @SerialName("faction banner")
    FACTION_BANNER,

    @SerialName("faction icon")
    FACTION_ICON,
}

@Serializable
class FrameText(
    val at: List<Float>,
    val width: Float,
    val height: Float,
    val size: Float,
    val lines: Float,
    val font: Int,
    val color: List<Float>,
    val mesh: Int? = null,
    val smallest: Float? = null,
    val fills: Boolean = false,
    val share: Float = 1f,
    val wraps: Boolean = false,
    val outline: Float = 0f,
    val outlineColor: List<Float>? = null,
    val cut: List<Float>? = null,
    val cutAtTop: Boolean = false,
)

/** One thing to paint, with everything that the card itself has to do with it. */
data class CardLayer(
    val mesh: Int,
    val piece: Int,
    val at: List<Float>,
    val paint: PartPaint,
    /** The number of its texture, or [ART], [MODEL], [BACKDROP] or [NOTHING]. */
    val first: Int,
    val firstPart: List<Float>,
    val second: Int,
    val secondPart: List<Float>,
    val color: List<Float>,
    val secondColor: List<Float>,
    /** What a card with two classes has in place of [first] from [split] to the right. */
    val right: Int? = null,
    val split: Float = 0f,
) {
    /** The numbers of all its textures. */
    val textures: List<Int> get() = listOfNotNull(first, second, right).filter { it >= 0 }

    companion object {
        const val ART = -1
        const val NOTHING = -2

        /** The picture of a diamond card's scene. */
        const val MODEL = -3

        /** What can be seen behind the scene. */
        const val BACKDROP = -4

        /** The mesh of a flat square. */
        const val SQUARE = -1
    }
}
