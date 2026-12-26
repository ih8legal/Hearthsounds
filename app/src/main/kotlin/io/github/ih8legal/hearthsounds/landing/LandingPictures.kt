package io.github.ih8legal.hearthsounds.landing

import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Rect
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
    suspend fun dust(index: CardIndex): Bitmap = load("dust", index, FrameList::dust) { it.picture(DUST) }

    /** Cracks that glow. This is light, so it is black where nothing is. */
    suspend fun cracks(index: CardIndex): Bitmap = load("cracks", index, FrameList::cracks) { it.picture(GLOW) }

    /** The ground for the cards on the board that came with a card set, or on the first board. */
    suspend fun board(
        set: String,
        index: CardIndex,
    ): Bitmap =
        load("board $set", index, { it.board(set) }) {
            val colors = it.colors(WHITE, BOARD)
            picture(Ground.withoutLine(colors, BOARD.width(), BOARD.top), BOARD.width())
        }

    private suspend fun load(
        name: String,
        index: CardIndex,
        number: (FrameList) -> Int?,
        draw: (Texture) -> Bitmap,
    ): Bitmap =
        pictures.get("$name ${index.frames}") {
            val list = lists.of(index).content
            val source = list.texture(number(list) ?: throw IOException("The list has no $name"))
            parts.load(source.place, list.servers) { bytes -> draw(Texture(source.width, source.height, source.pixels(bytes))) }
        }

    /** @property rgba its pixels, the lowest row first */
    private class Texture(
        val width: Int,
        val height: Int,
        val rgba: ByteArray,
    ) {
        /** The colors of a part of it, the highest row first. */
        fun colors(
            light: Light,
            part: Rect,
        ): IntArray =
            IntArray(part.width() * part.height()) { i ->
                val row = height - 1 - part.top - i / part.width()
                val at = (row * width + part.left + i % part.width()) * 4

                fun color(k: Int) = ((rgba[at + k].toInt() and 0xff) * light.left[k] + light.added[k]).toInt()
                Color.argb(rgba[at + 3].toInt() and 0xff, color(0), color(1), color(2))
            }

        fun picture(light: Light): Bitmap = picture(colors(light, Rect(0, 0, width, height)), width)
    }

    /** What becomes of a texture's red, green and blue: how much of them is left, and how much comes on top. */
    private class Light(
        val left: List<Float>,
        val added: List<Int> = listOf(0, 0, 0),
    )

    private companion object {
        val WHITE = Light(listOf(1f, 1f, 1f))

        /** Dust has almost the color of most boards, so it is made paler to be seen on them. */
        val DUST = Light(listOf(0.75f, 0.735f, 0.705f), added = listOf(63, 61, 57))

        /** This is close to how bright the cracks are right after a landing. */
        val GLOW = Light(listOf(0.59f, 0.75f, 1f))

        /** All boards are 1024 pixels wide and 512 high. In this part of them there is nothing but the ground. */
        val BOARD = Rect(130, 57, 470, 443)

        fun picture(
            colors: IntArray,
            width: Int,
        ): Bitmap = Bitmap.createBitmap(colors, width, colors.size / width, Bitmap.Config.ARGB_8888)
    }
}
