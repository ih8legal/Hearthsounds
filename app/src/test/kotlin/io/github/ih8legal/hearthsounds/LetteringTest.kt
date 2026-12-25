package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.cards.FrameText
import io.github.ih8legal.hearthsounds.cards.LaidOut
import io.github.ih8legal.hearthsounds.cards.Letterform
import io.github.ih8legal.hearthsounds.cards.Letters
import io.github.ih8legal.hearthsounds.cards.layOut
import io.github.ih8legal.hearthsounds.cards.words
import org.junit.Assert.assertEquals
import org.junit.Test

class LetteringTest {
    /** Every letter is as wide as half its height, and so is a space. */
    private val font =
        object : Letters {
            override val high = 1.25f

            override fun width(letter: Char) = 0.5f
        }

    private fun room(
        width: Float,
        height: Float,
        size: Float = 1f,
        smallest: Float? = 0.1f,
        wraps: Boolean = true,
        cut: List<Float>? = null,
        cutAtTop: Boolean = false,
        fills: Boolean = false,
        share: Float = 1f,
    ) = FrameText(
        at = emptyList(),
        width = width,
        height = height,
        size = size,
        lines = 1f,
        font = 0,
        color = emptyList(),
        smallest = smallest,
        wraps = wraps,
        cut = cut,
        cutAtTop = cutAtTop,
        fills = fills,
        share = share,
    )

    private fun LaidOut.read() = lines.map { line -> line.joinToString(" ") { word -> word.joinToString("") { it.letters } } }

    @Test
    fun `a word can have more than one form`() {
        val (line) = words("<b>Taunt</b>. <b>Gain <i>one</i></b>")
        assertEquals(
            listOf(
                listOf(Letterform("Taunt", bold = true), Letterform(".")),
                listOf(Letterform("Gain", bold = true)),
                listOf(Letterform("one", bold = true, slanted = true)),
            ),
            line,
        )
        assertEquals(listOf(listOf(listOf(Letterform("8\u00a0Health")))), words("8\u00a0Health"))
    }

    @Test
    fun `lines break where the room ends`() {
        // Ten letters fit on a line, but only nine on one that goes on from the line before.
        assertEquals(listOf("four words", "make two", "lines"), font.layOut("four words make two lines", room(5f, 10f)).read())
        assertEquals(listOf("Gain it.", "abcd efghi", "abcdef", "abcd"), font.layOut("Gain it.\nabcd efghi abcdef abcd", room(5f, 10f)).read())
    }

    @Test
    fun `letters get smaller until the text is low enough`() {
        val small = font.layOut("a b c d e f", room(1.5f, 2.6f))
        // It would be five lines at first. With letters of this size, there is room for three.
        assertEquals(listOf("a b", "c d", "e f"), small.read())
        assertEquals(0.6634f, small.size, 0.001f)
    }

    @Test
    fun `fixed lines stay as they are`() {
        val fixed = font.layOut("[x]these are\nfixed", room(3f, 5f))
        assertEquals(listOf("these are", "fixed"), fixed.read())
        // 4.5 wide has to become 3 wide, in steps of five percent.
        assertEquals(0.6634f, fixed.size, 0.001f)
    }

    @Test
    fun `a text stays out of the lower corners`() {
        val text = List(10) { "abc" }.joinToString(" ")
        val low = font.layOut(text, room(4.1f, 8f, cut = listOf(0.25f, 0.3f))).read()
        assertEquals(List(4) { "abc abc" } + List(2) { "abc" }, low)
    }

    @Test
    fun `a text stays out of the upper corners only if it gets there`() {
        val room = room(4f, 5.2f, cut = listOf(0.4f, 0.2f), cutAtTop = true)
        assertEquals(listOf("abc abc", "abc"), font.layOut("abc abc abc", room).read())
        assertEquals(listOf("abc", "abc abc", "abc abc", "abc abc"), font.layOut("abc abc abc abc abc abc abc", room).read())
    }

    @Test
    fun `one line shrinks to fit its share of the width`() {
        val name = font.layOut("abcdefgh", room(4f, 1f, smallest = 0.5f, wraps = false, share = 0.8f))
        assertEquals(0.7738f, name.size, 0.001f)
        // Numbers have no smallest size. They may stick out.
        assertEquals(1f, font.layOut("10", room(0.5f, 0.5f, smallest = null, wraps = false)).size, 0f)
    }

    @Test
    fun `a minion's types fill their room but don't outgrow it`() {
        assertEquals(1f, font.layOut("Mech", room(9f, 9f, fills = true)).size, 0f)
        assertEquals(0.75f, font.layOut("Mech", room(1.5f, 9f, fills = true)).size, 0.001f)
        assertEquals(0.8f, font.layOut("Mech\nBeast", room(9f, 2f, fills = true)).size, 0.001f)
    }
}
