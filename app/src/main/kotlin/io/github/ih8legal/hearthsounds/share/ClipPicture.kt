package io.github.ih8legal.hearthsounds.share

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.text.TextPaint
import android.text.TextUtils
import kotlin.math.max

/** Draws the square picture a clip shows: the art, the card's name, the sound's name and its waveform. */
object ClipPicture {
    const val SIZE = 720
    private const val EDGE = 40f
    private const val SHADE_TOP = 380f
    private const val WAVE_MIDDLE = 652f
    private const val WAVE_HEIGHT = 64f
    private const val NO_ART = 0xFF571415.toInt()
    private const val SHADE = 0xE6170C06.toInt()
    private const val INK = 0xFFFFF8F1.toInt()
    private const val GOLD = 0xFFFBC953.toInt()

    fun draw(
        art: Bitmap?,
        cardName: String,
        soundName: String,
        peaks: FloatArray,
    ): Bitmap {
        val picture = Bitmap.createBitmap(SIZE, SIZE, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(picture)
        val size = SIZE.toFloat()
        canvas.drawColor(NO_ART)
        if (art != null) {
            val scale = max(size / art.width, size / art.height)
            val matrix = Matrix()
            matrix.setScale(scale, scale)
            matrix.postTranslate((size - art.width * scale) / 2, (size - art.height * scale) / 2)
            canvas.drawBitmap(art, matrix, Paint(Paint.FILTER_BITMAP_FLAG))
        }
        val shade = Paint()
        shade.shader = LinearGradient(0f, SHADE_TOP, 0f, size, SHADE and 0xFFFFFF, SHADE, Shader.TileMode.CLAMP)
        canvas.drawRect(0f, SHADE_TOP, size, size, shade)

        text(canvas, cardName, 48f, Typeface.create("sans-serif-medium", Typeface.NORMAL), 560f)
        text(canvas, soundName, 30f, Typeface.create("sans-serif", Typeface.NORMAL), 602f)
        wave(canvas, peaks)
        return picture
    }

    private fun text(
        canvas: Canvas,
        text: String,
        size: Float,
        face: Typeface,
        baseline: Float,
    ) {
        val paint = TextPaint(Paint.ANTI_ALIAS_FLAG)
        paint.color = INK
        paint.textSize = size
        paint.typeface = face
        val fitted = TextUtils.ellipsize(text, paint, SIZE - 2 * EDGE, TextUtils.TruncateAt.END)
        canvas.drawText(fitted, 0, fitted.length, EDGE, baseline, paint)
    }

    private fun wave(
        canvas: Canvas,
        peaks: FloatArray,
    ) {
        val paint = Paint(Paint.ANTI_ALIAS_FLAG)
        paint.color = GOLD
        val step = (SIZE - 2 * EDGE) / peaks.size
        val bar = step * 0.6f
        for (i in peaks.indices) {
            val half = max(bar, peaks[i] * WAVE_HEIGHT) / 2
            val left = EDGE + i * step
            canvas.drawRoundRect(RectF(left, WAVE_MIDDLE - half, left + bar, WAVE_MIDDLE + half), bar / 2, bar / 2, paint)
        }
    }
}
