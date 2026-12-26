package io.github.ih8legal.hearthsounds.landing

import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Rect
import io.github.ih8legal.hearthsounds.art.TextureSource
import io.github.ih8legal.hearthsounds.cards.FrameList
import io.github.ih8legal.hearthsounds.cards.of
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.Loads
import io.github.ih8legal.hearthsounds.data.PartStore
import kotlinx.coroutines.CoroutineScope
import java.io.IOException

/** What is around a card on its page: a board of the game, and what a card leaves there when it lands. */
class LandingPictures(
    private val lists: DrawingLists<FrameList>,
    private val parts: PartStore,
    scope: CoroutineScope,
) {
    private val pictures = Loads<String, Bitmap>(scope, most = 4)

    /**
     * Clouds of dust. There are four, two by two.
     *
     * @throws IOException if they can't be loaded, like the others
     */
    suspend fun dust(index: CardIndex): Bitmap = load("dust", index, DUST) { it.dust }

    /** Cracks that glow. This is light, so it is black where nothing is. */
    suspend fun cracks(index: CardIndex): Bitmap = load("cracks", index, GLOW) { it.cracks }

    /** The place for the cards on the board that came with a card set, or on the first board. */
    suspend fun board(
        set: String,
        index: CardIndex,
    ): Bitmap = load("board $set", index, WHITE, BOARD) { it.board(set) }

    /**
     * @param light how much of its red, green and blue is left
     * @param part which part of the texture is needed, if it isn't all of it
     */
    private suspend fun load(
        name: String,
        index: CardIndex,
        light: FloatArray,
        part: Rect? = null,
        number: (FrameList) -> Int?,
    ): Bitmap =
        pictures.get("$name ${index.frames}") {
            val list = lists.of(index).content
            val source = list.texture(number(list) ?: throw IOException("The list has no $name"))
            parts.load(source.place, list.servers) { bytes -> source.picture(source.pixels(bytes), light, part) }
        }

    /** @param rgba the texture's pixels, the lowest row first */
    private fun TextureSource.picture(
        rgba: ByteArray,
        light: FloatArray,
        part: Rect?,
    ): Bitmap {
        val room = part ?: Rect(0, 0, width, height)
        val colors =
            IntArray(room.width() * room.height()) { i ->
                val row = height - 1 - room.top - i / room.width()
                val at = (row * width + room.left + i % room.width()) * 4

                fun color(k: Int) = ((rgba[at + k].toInt() and 0xff) * light[k]).toInt()
                Color.argb(rgba[at + 3].toInt() and 0xff, color(0), color(1), color(2))
            }
        return Bitmap.createBitmap(colors, room.width(), room.height(), Bitmap.Config.ARGB_8888)
    }

    private companion object {
        val WHITE = floatArrayOf(1f, 1f, 1f)

        /** This is what the light on the game's board makes of dust, */
        val DUST = floatArrayOf(0.8f, 0.73f, 0.65f)

        /** and this is close to how bright the cracks are right after a landing. */
        val GLOW = floatArrayOf(0.59f, 0.75f, 1f)

        /** All boards are 1024 pixels wide and 512 high. In this part of them there is nothing but the ground. */
        val BOARD = Rect(130, 57, 470, 443)
    }
}
