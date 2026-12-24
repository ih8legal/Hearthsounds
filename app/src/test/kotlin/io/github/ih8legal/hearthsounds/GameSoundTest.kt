package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.audio.GameSound
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder

class GameSoundTest {
    private fun bytes(
        size: Int,
        fill: ByteBuffer.() -> Unit,
    ): ByteArray = ByteBuffer.allocate(size).order(ByteOrder.LITTLE_ENDIAN).apply(fill).array()

    /** A sound bank the way the game's are. [extras] are the notes after the sound's first header: kind to value. */
    private fun bank(
        data: ByteArray,
        kind: Int = 15,
        rateCode: Int = 8,
        channelCode: Int = 1,
        frames: Int = 22050,
        extras: List<Pair<Int, ByteArray>> = listOf(11 to checksum),
        version: Int = 1,
        count: Int = 1,
        name: ByteArray = ByteArray(0),
    ): ByteArray {
        val facts =
            (if (extras.isEmpty()) 0L else 1L) or (rateCode.toLong() shl 1) or (channelCode.toLong() shl 5) or
                (12L shl 7) or (frames.toLong() shl 34)
        val headers =
            extras.foldIndexed(bytes(8) { putLong(facts) }) { i, all, (about, value) ->
                val more = if (i < extras.lastIndex) 1 else 0
                all + bytes(4) { putInt(more or (value.size shl 1) or (about shl 25)) } + value
            }
        val start =
            "FSB5".toByteArray() +
                bytes(24) {
                    putInt(version).putInt(count).putInt(headers.size).putInt(name.size).putInt(data.size).putInt(kind)
                }
        return start.copyOf(if (version == 0) 64 else 60) + headers + name + data
    }

    private val checksum = bytes(4) { putInt(0xD6E0BBD4.toInt()) }

    private fun packets(vararg packets: String) =
        packets.fold(ByteArray(0)) { all, p -> all + bytes(2) { putShort(p.length.toShort()) } + p.toByteArray() }

    @Test
    fun `a Vorbis sound says what a decoder needs to know`() {
        val sound = GameSound(bank(packets("one", "and two") + ByteArray(20)))
        assertEquals(listOf(2, 44100, 22050), listOf(sound.channels, sound.rate, sound.frames))
        assertEquals(3605052372, sound.header)
        assertEquals(listOf("one", "and two"), sound.packets().map { it.decodeToString() })
    }

    @Test
    fun `other rates, names and notes don't get in the way`() {
        val extras = listOf(2 to bytes(4) { putInt(37800) }, 11 to checksum + ByteArray(12), 13 to ByteArray(6))
        for (version in 0..1) {
            val sound = GameSound(bank(packets("one"), extras = extras, channelCode = 0, version = version, name = ByteArray(32)))
            assertEquals(listOf(1, 37800), listOf(sound.channels, sound.rate))
            assertEquals(3605052372, sound.header)
            assertEquals(listOf("one"), sound.packets().map { it.decodeToString() })
        }
        val rates = (1..9).map { GameSound(bank(packets("a"), rateCode = it)).rate }
        assertEquals(listOf(8000, 11000, 11025, 16000, 22050, 24000, 32000, 44100, 48000), rates)
    }

    @Test
    fun `the first Vorbis header is made from the facts`() {
        val header = GameSound(bank(packets("one"))).identification()
        val expected = byteArrayOf(1) + "vorbis".toByteArray() + byteArrayOf(0, 0, 0, 0, 2, 0x44, 0xAC.toByte()) + ByteArray(14)
        assertArrayEquals(expected + byteArrayOf(0xB8.toByte(), 1), header)
    }

    @Test
    fun `a plain sound is read as it is`() {
        val data = bytes(12) { shortArrayOf(1, -2, 3, -4, 0, 0).forEach(::putShort) }
        val sound = GameSound(bank(data, kind = 2, frames = 2, extras = emptyList()))
        assertNull(sound.header)
        assertArrayEquals(shortArrayOf(1, -2, 3, -4), sound.plain())
    }

    @Test
    fun `anything else is refused instead of crashing the app`() {
        val good = bank(packets("one", "and two"))
        val bad =
            mapOf(
                "an Ogg file" to "OggS".toByteArray() + ByteArray(100),
                "nothing" to ByteArray(0),
                "two sounds" to bank(packets("one"), count = 2),
                "an unknown kind" to bank(packets("one"), kind = 7),
                "an unknown rate" to bank(packets("one"), rateCode = 0),
                "a rate of zero" to bank(packets("one"), extras = listOf(2 to ByteArray(4), 11 to checksum)),
                "no header named" to bank(packets("one"), extras = emptyList()),
            ) + (0 until good.size).associate { "cut at $it" to good.copyOf(it) }
        for ((what, bytes) in bad) assertThrows(what, IOException::class.java) { GameSound(bytes) }
        assertThrows(IOException::class.java) { GameSound(bank(byteArrayOf(9, 0, 1))).packets() }
        assertThrows(IOException::class.java) { GameSound(bank(ByteArray(6), kind = 2, frames = 2)).plain() }
        assertTrue(GameSound.isOne(good))
        assertFalse(GameSound.isOne("OggS plus more".toByteArray()))
    }

    @Test
    fun `random damage never causes more than a read error`() {
        val good = bank(packets("one", "and two"), extras = listOf(2 to bytes(4) { putInt(48000) }, 11 to checksum))
        val random = java.util.Random(1)
        repeat(20_000) {
            val bad = good.copyOf()
            repeat(1 + random.nextInt(3)) { bad[random.nextInt(bad.size)] = random.nextInt().toByte() }
            try {
                GameSound(bad).run { if (header == null) plain() else packets() }
            } catch (_: IOException) {
            }
        }
    }
}
