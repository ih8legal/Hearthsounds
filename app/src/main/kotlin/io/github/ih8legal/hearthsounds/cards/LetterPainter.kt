package io.github.ih8legal.hearthsounds.cards

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.fonts.Font
import android.graphics.fonts.FontFamily
import java.util.concurrent.ConcurrentHashMap
import kotlin.math.ceil

/** One of the game's fonts, ready to write with. */
class LetterPainter(
    font: GameFont,
    bytes: ByteArray,
) : Letters {
    private val typeface =
        Typeface
            .CustomFallbackBuilder(FontFamily.Builder(Font.Builder(directBuffer(bytes, font.start, font.size)).build()).build())
            .build()

    override val high = font.high
    private val up = font.up

    private val widths = ConcurrentHashMap<Char, Float>()

    /** The game rounds the width of every letter to a fortieth of its size. */
    override fun width(letter: Char): Float =
        widths.getOrPut(letter) {
            val shown = if (letter == FIXED_SPACE) ' ' else letter
            (paint(1000f).measureText(shown.toString()) / 1000 * STEPS + 0.5f).toInt() / STEPS
        }

    private fun paint(size: Float) =
        Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG or Paint.LINEAR_TEXT_FLAG).also {
            it.typeface = typeface
            it.textSize = size
            it.hinting = Paint.HINTING_OFF
        }

    /**
     * A text on a clear picture of its room.
     *
     * @param density how many pixels there are for one unit of length
     * @param margin what the picture has around the room, so that no letter is cut off
     */
    fun write(
        text: String,
        room: FrameText,
        density: Float,
        margin: Float,
    ): Bitmap {
        val laidOut = layOut(text, room)
        val width = (room.width + 2 * margin) * density
        val height = (room.height + 2 * margin) * density
        val picture = Bitmap.createBitmap(ceil(width).toInt(), ceil(height).toInt(), Bitmap.Config.ARGB_8888)
        val canvas = Canvas(picture)
        val size = laidOut.size * density
        val paint = paint(size)
        val top = (height - height(laidOut.lines.size, room.lines) * size) / 2

        fun draw(isOutline: Boolean) =
            laidOut.lines.forEachIndexed { i, line ->
                val y = top + (up + i * room.lines * high) * size
                var x = (width - lineWidth(line) * size) / 2
                for (word in line) {
                    for (form in word) {
                        paint.textSkewX = if (form.slanted) SLANT else 0f
                        for (letter in form.letters) {
                            if (letter != FIXED_SPACE) {
                                val shifts = if (form.bold && !isOutline) BOLD else REGULAR
                                for (shift in shifts) canvas.drawText(letter.toString(), x + shift * size, y, paint)
                            }
                            x += width(letter) * size
                        }
                    }
                    x += width(' ') * size
                }
            }

        val outlineColor = room.outlineColor
        if (room.outline > 0 && outlineColor != null) {
            paint.color = color(outlineColor)
            paint.style = Paint.Style.FILL_AND_STROKE
            paint.strokeJoin = Paint.Join.ROUND
            paint.strokeWidth = 2 * room.outline * size
            draw(isOutline = true)
        }
        paint.color = color(room.color)
        paint.style = Paint.Style.FILL
        draw(isOutline = false)
        return picture
    }

    private fun color(numbers: List<Float>): Int = Color.argb(numbers[3], numbers[0], numbers[1], numbers[2])

    private companion object {
        const val FIXED_SPACE = '\u00a0'
        const val STEPS = 40f
        const val SLANT = -0.2f
        val REGULAR = floatArrayOf(0f)

        /** The game has no bold letters. It makes the lines of the usual ones a bit wider, and so does this. */
        val BOLD = floatArrayOf(-0.03f, 0f, 0.03f)
    }
}
