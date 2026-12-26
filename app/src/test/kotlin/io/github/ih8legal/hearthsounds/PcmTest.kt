package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.audio.Pcm
import io.github.ih8legal.hearthsounds.audio.PcmMixer
import io.github.ih8legal.hearthsounds.audio.WavWriter
import io.github.ih8legal.hearthsounds.audio.write
import io.github.ih8legal.hearthsounds.audio.Waveform
import io.github.ih8legal.hearthsounds.data.SoundStart
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Test
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder

class PcmTest {
    private fun pcm(
        vararg samples: Int,
        channels: Int = 1,
        rate: Int = 1000,
    ) = Pcm(ShortArray(samples.size) { samples[it].toShort() }, channels, rate)

    private fun mix(vararg sounds: Pcm) = PcmMixer.mix(sounds.map { it to SoundStart() })

    @Test
    fun `one sound is left alone`() {
        val only = pcm(1, 2, 3)
        assertSame(only, mix(only))
    }

    @Test
    fun `mixing adds the sounds and lasts as long as the longest`() {
        val mixed = mix(pcm(10, 20, 30, 40), pcm(1, 2))
        assertArrayEquals(shortArrayOf(11, 22, 30, 40), mixed.samples)
    }

    @Test
    fun `loud sounds are turned down instead of clipping`() {
        val mixed = mix(pcm(30000, 15000), pcm(30000, 15000))
        assertEquals(Short.MAX_VALUE.toInt(), mixed.samples[0].toInt())
        assertEquals(16383, mixed.samples[1].toInt())
    }

    @Test
    fun `mono and stereo at different rates line up`() {
        val mixed = mix(pcm(100, 100, rate = 1000), pcm(1, 2, 1, 2, 1, 2, 1, 2, channels = 2, rate = 2000))
        assertEquals(2, mixed.channels)
        assertEquals(2000, mixed.sampleRate)
        assertArrayEquals(shortArrayOf(101, 102, 101, 102, 101, 102, 101, 102), mixed.samples)
    }

    @Test
    fun `a sound can wait for the others and be turned down`() {
        val voice = pcm(100, 100, 100, rate = 10) to SoundStart(0.2f)
        val music = pcm(1000, 1000, 1000, rate = 10) to SoundStart(volume = 0.5f)
        assertArrayEquals(shortArrayOf(500, 500, 600, 100, 100), PcmMixer.mix(listOf(voice, music)).samples)
        // Nobody waits for nothing.
        val late = pcm(1, 2, 1, 2, channels = 2, rate = 10) to SoundStart(0.7f)
        val later = pcm(5, 6, channels = 2, rate = 10) to SoundStart(1f)
        assertArrayEquals(shortArrayOf(1, 2, 1, 2, 0, 0, 5, 6), PcmMixer.mix(listOf(late, later)).samples)
        // The others may be missing.
        assertArrayEquals(shortArrayOf(500, 250), PcmMixer.mix(listOf(pcm(1000, 500) to SoundStart(0.7f, 0.5f))).samples)

        // A sound can be over before its end. It gets quieter over the last quarter of a second then.
        val hum = pcm(100, 100, 100, 100, 100, 100, 100, 100, rate = 8)
        assertArrayEquals(shortArrayOf(100, 100, 100, 100, 50), PcmMixer.mix(listOf(hum to SoundStart(lasts = 0.625f))).samples)
        assertEquals(8, PcmMixer.mix(listOf(hum to SoundStart(lasts = 9f))).samples.size)
    }

    @Test
    fun `the waveform follows the loudness and tops out at one`() {
        val peaks = Waveform.peaks(pcm(0, 0, 100, -100, 200, -200), 3)
        assertArrayEquals(floatArrayOf(0f, 0.5f, 1f), peaks, 0.001f)
    }

    @Test
    fun `silence and very short sounds have a flat waveform`() {
        assertArrayEquals(FloatArray(4), Waveform.peaks(pcm(0, 0), 4), 0f)
        assertEquals(4, Waveform.peaks(pcm(5), 4).size)
        assertArrayEquals(FloatArray(4), Waveform.peaks(pcm(), 4), 0f)
    }

    @Test
    fun `the WAV header matches the sound`() {
        val file = File.createTempFile("test", ".wav")
        try {
            WavWriter.write(pcm(1, -1, 2, -2, channels = 2, rate = 44100), file)
            val bytes = file.readBytes()
            val header = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
            assertEquals(52, bytes.size)
            assertEquals("RIFF", String(bytes, 0, 4))
            assertEquals("WAVEfmt ", String(bytes, 8, 8))
            assertEquals(44, header.getInt(4))
            assertEquals(2, header.getShort(22).toInt())
            assertEquals(44100, header.getInt(24))
            assertEquals(176400, header.getInt(28))
            assertEquals(8, header.getInt(40))
            assertEquals(-2, header.getShort(50).toInt())
        } finally {
            file.delete()
        }
    }
}
