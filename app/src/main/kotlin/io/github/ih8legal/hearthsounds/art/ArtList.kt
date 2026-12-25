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
    val version: String,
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

    fun texture(number: Int): TextureSource {
        val about = textures[number]
        return TextureSource(
            place = GamePlace(files[about[0]], about.drop(TextureSource.NUMBERS)),
            width = about[1],
            height = about[2],
            format = about[3],
            tilesAcross = about[4] == 0,
            tilesUp = about[5] == 0,
        )
    }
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
    companion object {
        /** How many numbers come before a texture's place. */
        const val NUMBERS = 6
    }
}
