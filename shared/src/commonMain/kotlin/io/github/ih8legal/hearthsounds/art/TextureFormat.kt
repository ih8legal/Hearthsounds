package io.github.ih8legal.hearthsounds.art

import io.github.ih8legal.hearthsounds.data.IOException

/** The formats that the game's textures have, with Unity's numbers for them. */
object TextureFormat {
    private const val RGB = 3
    private const val RGBA = 4
    private const val DXT1 = 10
    private const val DXT5 = 12
    private const val SIDE = 4

    /**
     * A texture's pixels as bytes of red, green, blue and alpha. Like in the game's files, the lowest row comes first.
     *
     * @throws IOException if there are too few bytes, or the format is unknown
     */
    fun decode(
        bytes: ByteArray,
        width: Int,
        height: Int,
        format: Int,
    ): ByteArray =
        try {
            when (format) {
                RGB -> rgb(bytes, width * height)
                RGBA -> bytes.copyOfRange(0, width * height * 4)
                DXT1 -> blocks(bytes, width, height, withAlpha = false)
                DXT5 -> blocks(bytes, width, height, withAlpha = true)
                else -> throw IOException("Unknown texture format $format")
            }
        } catch (e: IndexOutOfBoundsException) {
            throw IOException("Too few bytes", e)
        }

    private fun rgb(
        bytes: ByteArray,
        pixels: Int,
    ): ByteArray {
        val out = ByteArray(pixels * 4) { -1 }
        for (i in 0 until pixels) bytes.copyInto(out, i * 4, i * 3, i * 3 + 3)
        return out
    }

    /**
     * Squares of four by four pixels. Each has two colors and picks one of them, or a mix, for every pixel. With DXT5
     * the same goes for alpha, in eight bytes before the colors.
     */
    private fun blocks(
        bytes: ByteArray,
        width: Int,
        height: Int,
        withAlpha: Boolean,
    ): ByteArray {
        val out = ByteArray(width * height * 4)
        val colors = IntArray(4 * 4)
        val alphas = IntArray(8)
        var at = 0
        for (top in 0 until height step SIDE) {
            for (left in 0 until width step SIDE) {
                var alphaBits = 0L
                if (withAlpha) {
                    readAlphas(bytes, at, alphas)
                    for (i in 0 until 6) alphaBits = alphaBits or (bytes.u(at + 2 + i).toLong() shl 8 * i)
                    at += 8
                }
                readColors(bytes, at, colors, withAlpha)
                val bits = bytes.u(at + 4) or (bytes.u(at + 5) shl 8) or (bytes.u(at + 6) shl 16) or (bytes.u(at + 7) shl 24)
                at += 8
                for (i in 0 until SIDE * SIDE) {
                    val x = left + i % SIDE
                    val y = top + i / SIDE
                    if (x >= width || y >= height) continue
                    val color = (bits ushr 2 * i and 3) * 4
                    val pixel = (y * width + x) * 4
                    for (part in 0 until 4) out[pixel + part] = colors[color + part].toByte()
                    if (withAlpha) out[pixel + 3] = alphas[(alphaBits ushr 3 * i and 7).toInt()].toByte()
                }
            }
        }
        return out
    }

    private fun readColors(
        bytes: ByteArray,
        at: Int,
        colors: IntArray,
        always4: Boolean,
    ) {
        val first = bytes.u(at) or (bytes.u(at + 1) shl 8)
        val second = bytes.u(at + 2) or (bytes.u(at + 3) shl 8)
        for ((i, color) in intArrayOf(first, second).withIndex()) {
            colors[i * 4] = (color shr 11) * 255 / 31
            colors[i * 4 + 1] = (color shr 5 and 63) * 255 / 63
            colors[i * 4 + 2] = (color and 31) * 255 / 31
        }
        val four = always4 || first > second
        for (part in 0 until 3) {
            val a = colors[part]
            val b = colors[4 + part]
            colors[8 + part] = if (four) (2 * a + b) / 3 else (a + b) / 2
            colors[12 + part] = if (four) (a + 2 * b) / 3 else 0
        }
        for (i in 0 until 4) colors[i * 4 + 3] = if (i == 3 && !four) 0 else 255
    }

    private fun readAlphas(
        bytes: ByteArray,
        at: Int,
        alphas: IntArray,
    ) {
        val a = bytes.u(at)
        val b = bytes.u(at + 1)
        alphas[0] = a
        alphas[1] = b
        if (a > b) {
            for (i in 1..6) alphas[i + 1] = ((7 - i) * a + i * b) / 7
        } else {
            for (i in 1..4) alphas[i + 1] = ((5 - i) * a + i * b) / 5
            alphas[6] = 0
            alphas[7] = 255
        }
    }

    private fun ByteArray.u(at: Int) = this[at].toInt() and 0xFF
}
