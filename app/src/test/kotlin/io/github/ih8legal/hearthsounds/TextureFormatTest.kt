package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.art.TextureFormat
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.io.IOException

class TextureFormatTest {
    private fun bytes(vararg numbers: Int) = ByteArray(numbers.size) { numbers[it].toByte() }

    /** The pixels as text, such as FF000080 for a red one that is half there. */
    private fun pixels(
        bytes: ByteArray,
        width: Int,
        height: Int,
        format: Int,
    ): List<String> =
        TextureFormat
            .decode(bytes, width, height, format)
            .asList()
            .chunked(4)
            .map { pixel -> pixel.joinToString("") { "%02X".format(it) } }

    /** Red and blue, and which of a block's four colors each row of pixels has. */
    private val redAndBlue = bytes(0x00, 0xF8, 0x1F, 0x00, 0b11100100, 0b11100100, 0b00000000, 0b01010101)

    @Test
    fun `plain colors are taken as they are`() {
        assertEquals(listOf("0A141EFF", "28323CFF"), pixels(bytes(10, 20, 30, 40, 50, 60), 2, 1, 3))
        assertEquals(listOf("0A141E28"), pixels(bytes(10, 20, 30, 40), 1, 1, 4))
    }

    @Test
    fun `a packed block mixes two colors`() {
        val mixed = listOf("FF0000FF", "0000FFFF", "AA0055FF", "5500AAFF")
        val expected = mixed + mixed + List(4) { "FF0000FF" } + List(4) { "0000FFFF" }
        assertEquals(expected, pixels(redAndBlue, 4, 4, 10))
    }

    @Test
    fun `with the smaller color first, a block has one mix and a hole`() {
        val swapped = bytes(0x1F, 0x00, 0x00, 0xF8, 0b11100100, 0, 0, 0)
        assertEquals(listOf("0000FFFF", "FF0000FF", "7F007FFF", "00000000"), pixels(swapped, 4, 4, 10).take(4))
        // The format with alpha has no holes, whatever the order.
        assertEquals("AA0055FF", pixels(bytes(255, 255, 0, 0, 0, 0, 0, 0) + swapped, 4, 4, 12)[3])
    }

    @Test
    fun `a packed block can have alpha of its own`() {
        // The first eight pixels go through all eight steps.
        val steps = bytes(0b10001000, 0b11000110, 0b11111010, 0, 0, 0)

        fun alpha(
            first: Int,
            second: Int,
        ) = pixels(bytes(first, second) + steps + redAndBlue, 4, 4, 12).take(8).map { it.takeLast(2).toInt(16) }
        assertEquals(listOf(210, 0, 180, 150, 120, 90, 60, 30), alpha(210, 0))
        assertEquals(listOf(0, 200, 40, 80, 120, 160, 0, 255), alpha(0, 200))
    }

    @Test
    fun `a texture can end inside a block`() {
        assertEquals(listOf("FF0000FF", "0000FFFF", "FF0000FF", "0000FFFF"), pixels(redAndBlue, 2, 2, 10))
        assertEquals(6 * 5, pixels(ByteArray(4 * 8), 6, 5, 10).size)
    }

    @Test
    fun `too few bytes are noticed`() {
        for (format in listOf(3, 4, 10, 12)) {
            assertThrows(IOException::class.java) { TextureFormat.decode(ByteArray(20), 8, 8, format) }
        }
        assertThrows(IOException::class.java) { TextureFormat.decode(ByteArray(64), 4, 4, 25) }
    }
}
