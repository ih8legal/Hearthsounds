package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import kotlin.math.abs
import kotlin.math.roundToInt

private const val SIDE = 256

/** How bright each of 8 by 8 squares of a picture is, from 0 to z. Red counts the most, so mixed up colors show too. */
fun squares(picture: Bitmap): String {
    val flat = Bitmap.createBitmap(SIDE, SIDE, Bitmap.Config.ARGB_8888)
    Canvas(flat).apply {
        drawColor(Color.BLACK)
        drawBitmap(picture, null, RectF(0f, 0f, SIDE.toFloat(), SIDE.toFloat()), Paint(Paint.FILTER_BITMAP_FLAG))
    }
    val square = SIDE / 8
    val pixels = IntArray(SIDE * SIDE)
    flat.getPixels(pixels, 0, SIDE, 0, 0, SIDE, SIDE)
    val sums = DoubleArray(64)
    for ((i, pixel) in pixels.withIndex()) {
        val light = 0.5 * Color.red(pixel) + 0.3 * Color.green(pixel) + 0.2 * Color.blue(pixel)
        sums[i / SIDE / square * 8 + i % SIDE / square] += light / 255 / (square * square)
    }
    return sums.joinToString("") { (it * 35).roundToInt().toString(36) }
}

/** If two pictures are the same, except for what rounding does to them. */
fun fits(
    found: String,
    known: String,
) = found.length == known.length && found.indices.all { abs(found[it].digitToInt(36) - known[it].digitToInt(36)) <= 1 }
