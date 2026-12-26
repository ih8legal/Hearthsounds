package io.github.ih8legal.hearthsounds.audio

import io.github.ih8legal.hearthsounds.data.IOException
import io.github.ih8legal.hearthsounds.data.getIntLE
import io.github.ih8legal.hearthsounds.data.getLongLE
import io.github.ih8legal.hearthsounds.data.getUShortLE
import io.github.ih8legal.hearthsounds.data.putIntLE

/**
 * A sound the way the game stores it: an FMOD sound bank ("FSB5") with one sound in it. Nearly all of them are Vorbis
 * without its usual headers. The bank only names the header that describes the codes.
 */
class GameSound(
    bytes: ByteArray,
) {
    val channels: Int
    val rate: Int

    /** Samples per channel. A decoder can give a few more at the end. */
    val frames: Int

    /** The checksum of the Vorbis header it needs, or null if the sound is plain 16-bit audio. */
    val header: Long?

    /** The sound itself, without the bank around it. */
    private val data: ByteArray

    init {
        if (bytes.size < SHORT_START || MARK.indices.any { bytes[it] != MARK[it] }) throw IOException("Not a sound bank")
        val headersAt = if (bytes.getIntLE(4) == 0) LONG_START else SHORT_START
        val sizes = listOf(12, 16, 20).map(bytes::getIntLE) // of the headers, the names and the sound
        if (bytes.getIntLE(8) != 1 || sizes[0] < 8 || sizes.any { it !in 0..bytes.size } || headersAt + sizes.sum() > bytes.size) {
            throw IOException("Not one whole sound")
        }
        val dataAt = headersAt + sizes[0] + sizes[1]
        data = bytes.copyOfRange(dataAt, dataAt + sizes[2])

        val facts = bytes.getLongLE(headersAt)
        var rate = RATES.getOrNull((facts shr 1 and 0xF).toInt() - 1)
        channels = CHANNELS[(facts shr 5 and 3).toInt()]
        frames = (facts ushr 34).toInt()
        var checksum: Long? = null
        var at = headersAt + 8
        var more = facts and 1L == 1L
        while (more) {
            if (at + 4 > dataAt) throw IOException("The sound bank is damaged")
            val about = bytes.getIntLE(at)
            val size = about shr 1 and 0xFFFFFF
            if (size > dataAt - at - 4) throw IOException("The sound bank is damaged")
            val value = if (size < 4) null else bytes.getIntLE(at + 4)
            when (about ushr 25) {
                ABOUT_RATE -> rate = value
                ABOUT_VORBIS -> checksum = value?.toLong()?.and(0xFFFFFFFFL)
            }
            more = about and 1 == 1
            at += 4 + size
        }
        this.rate = rate?.takeIf { it > 0 } ?: throw IOException("Unknown sample rate")
        header =
            when (val kind = bytes.getIntLE(24)) {
                PCM_16 -> null
                VORBIS -> checksum ?: throw IOException("The sound names no Vorbis header")
                else -> throw IOException("Unknown kind of sound: $kind")
            }
    }

    /** The first header of a Vorbis file, which the game leaves out too. FMOD always uses the same block sizes. */
    fun identification(): ByteArray =
        ByteArray(30).apply {
            this[0] = 1
            VORBIS_TAG.copyInto(this, 1)
            putIntLE(7, 0)
            this[11] = channels.toByte()
            putIntLE(12, rate)
            putIntLE(16, 0)
            putIntLE(20, 0)
            putIntLE(24, 0)
            this[28] = (11 shl 4 or 8).toByte() // blocks of 2^8 = 256 and 2^11 = 2048 samples
            this[29] = 1
        }

    /** The Vorbis packets, each with its size before it in the bank. */
    fun packets(): List<ByteArray> {
        val packets = mutableListOf<ByteArray>()
        var at = 0
        while (data.size - at >= 2) {
            val size = data.getUShortLE(at)
            at += 2
            if (size == 0) break // filler up to the end
            if (size > data.size - at) throw IOException("The sound is cut off")
            packets += data.copyOfRange(at, at + size)
            at += size
        }
        return packets
    }

    /** The samples of a sound that isn't packed. */
    fun plain(): ShortArray {
        val size = frames.toLong() * channels
        if (size * 2 > data.size) throw IOException("The sound is cut off")
        return ShortArray(size.toInt()) { i -> data.getUShortLE(i * 2).toShort() }
    }

    private companion object {
        val MARK = "FSB5".encodeToByteArray()
        val VORBIS_TAG = "vorbis".encodeToByteArray()
        const val SHORT_START = 60
        const val LONG_START = 64
        const val PCM_16 = 2
        const val VORBIS = 15
        const val ABOUT_RATE = 2
        const val ABOUT_VORBIS = 11
        val RATES = listOf(8000, 11000, 11025, 16000, 22050, 24000, 32000, 44100, 48000)
        val CHANNELS = listOf(1, 2, 6, 8)
    }
}
