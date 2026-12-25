package io.github.ih8legal.hearthsounds.art

import io.github.ih8legal.hearthsounds.data.GameFile
import io.github.ih8legal.hearthsounds.data.GamePlace
import kotlinx.serialization.Serializable

/**
 * How the game draws the golden and signature art of one set's cards, and where Blizzard's servers keep the textures
 * for it. Made by tools/build_index.py.
 */
@Serializable
class ArtList(
    val servers: List<String>,
    private val files: List<GameFile>,
    /** For each texture: which file it is in, its width and height, its format, what is next to it, and its place. */
    private val textures: List<List<Int>>,
    private val cards: Map<String, Map<String, Look>>,
) {
    fun look(
        card: String,
        version: String,
    ): Look? = cards[card]?.get(version)

    fun texture(number: Int): TextureSource = TextureSource(files, textures[number])
}

/** A texture in the game's files. Where it doesn't tile, its edge goes on forever. */
data class TextureSource(
    val place: GamePlace,
    val width: Int,
    val height: Int,
    /** Unity's number for it, see TextureFormat. */
    val format: Int,
    val tilesAcross: Boolean,
    val tilesUp: Boolean,
) {
    /** From a list's row of numbers. The first one says which of the [files] it is in. */
    constructor(files: List<GameFile>, row: List<Int>) : this(
        place = GamePlace(files[row[0]], row.drop(6)),
        width = row[1],
        height = row[2],
        format = row[3],
        tilesAcross = row[4] == 0,
        tilesUp = row[5] == 0,
    )

    /** Its pixels from the bytes at its [place], see [TextureFormat.decode]. */
    fun pixels(bytes: ByteArray): ByteArray = TextureFormat.decode(bytes, width, height, format)
}
