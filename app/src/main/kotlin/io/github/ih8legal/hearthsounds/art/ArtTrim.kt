package io.github.ih8legal.hearthsounds.art

import android.graphics.Bitmap
import coil3.size.Size
import coil3.transform.Transformation

/** Some art comes with white bars at the edges. This finds the picture inside them. */
object ArtTrim {
    data class Bounds(
        val left: Int,
        val top: Int,
        val right: Int,
        val bottom: Int,
    ) {
        val width: Int get() = right - left
        val height: Int get() = bottom - top
    }

    private const val WHITE = 246
    private const val SAMPLES = 48

    /** Never cuts away more than this share of a side, so a picture of snow stays whole. */
    private const val MOST = 0.35f

    /** @param pixel the color at x, y as ARGB */
    fun bounds(
        width: Int,
        height: Int,
        pixel: (Int, Int) -> Int,
    ): Bounds {
        fun white(color: Int) =
            (color ushr 24) < 8 ||
                ((color shr 16 and 0xFF) >= WHITE && (color shr 8 and 0xFF) >= WHITE && (color and 0xFF) >= WHITE)

        fun columnIsWhite(x: Int) = (0 until SAMPLES).all { white(pixel(x, it * (height - 1) / (SAMPLES - 1))) }

        fun rowIsWhite(y: Int) = (0 until SAMPLES).all { white(pixel(it * (width - 1) / (SAMPLES - 1), y)) }

        fun edge(
            size: Int,
            isWhite: (Int) -> Boolean,
        ): Int {
            val most = (size * MOST).toInt()
            var cut = 0
            while (cut < most && isWhite(cut)) cut++
            return when (cut) {
                0 -> 0
                most -> 0
                // One more line for the soft edge between the bar and the picture.
                else -> cut + 1
            }
        }

        val left = edge(width, ::columnIsWhite)
        val right = width - edge(width) { columnIsWhite(width - 1 - it) }
        val top = edge(height, ::rowIsWhite)
        val bottom = height - edge(height) { rowIsWhite(height - 1 - it) }
        return Bounds(left, top, right, bottom)
    }

    fun trim(bitmap: Bitmap): Bitmap {
        val b = bounds(bitmap.width, bitmap.height, bitmap::getPixel)
        if (b.width == bitmap.width && b.height == bitmap.height) return bitmap
        return Bitmap.createBitmap(bitmap, b.left, b.top, b.width, b.height)
    }
}

/** Applies [ArtTrim] to images as they load. */
class TrimWhiteBars : Transformation() {
    override val cacheKey: String = "trim-white-bars-1"

    override suspend fun transform(
        input: Bitmap,
        size: Size,
    ): Bitmap = ArtTrim.trim(input)
}
