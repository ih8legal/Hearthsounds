package io.github.ih8legal.hearthsounds.audio

import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder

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
    private val data: ByteBuffer

    init {
        if (!isOne(bytes)) throw IOException("Not a sound bank")
        val bank = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
        if (bytes.size < SHORT_START) throw IOException("The sound bank is cut off")
        val headersAt = if (bank.getInt(4) == 0) LONG_START else SHORT_START
        val sizes = listOf(12, 16, 20).map(bank::getInt) // of the headers, the names and the sound
        if (bank.getInt(8) != 1 || sizes[0] < 8 || sizes.any { it !in 0..bytes.size } || headersAt + sizes.sum() > bytes.size) {
            throw IOException("Not one whole sound")
        }
        val dataAt = headersAt + sizes[0] + sizes[1]
        data = ByteBuffer.wrap(bytes, dataAt, sizes[2]).slice()

        val facts = bank.getLong(headersAt)
        var rate = RATES.getOrNull((facts shr 1 and 0xF).toInt() - 1)
        channels = CHANNELS[(facts shr 5 and 3).toInt()]
        frames = (facts ushr 34).toInt()
        var checksum: Long? = null
        var at = headersAt + 8
        var more = facts and 1L == 1L
        while (more) {
            if (at + 4 > dataAt) throw IOException("The sound bank is damaged")
            val about = bank.getInt(at)
            val size = about shr 1 and 0xFFFFFF
            if (size > dataAt - at - 4) throw IOException("The sound bank is damaged")
            val value = if (size < 4) null else bank.getInt(at + 4)
            when (about ushr 25) {
                ABOUT_RATE -> rate = value
                ABOUT_VORBIS -> checksum = value?.toLong()?.and(0xFFFFFFFFL)
            }
            more = about and 1 == 1
            at += 4 + size
        }
        this.rate = rate?.takeIf { it > 0 } ?: throw IOException("Unknown sample rate")
        header =
            when (val kind = bank.getInt(24)) {
                PCM_16 -> null
                VORBIS -> checksum ?: throw IOException("The sound names no Vorbis header")
                else -> throw IOException("Unknown kind of sound: $kind")
            }
    }

    /** The first header of a Vorbis file, which the game leaves out too. FMOD always uses the same block sizes. */
    fun identification(): ByteArray =
        ByteBuffer
            .allocate(30)
            .order(ByteOrder.LITTLE_ENDIAN)
            .put(1)
            .put("vorbis".toByteArray())
            .putInt(0)
            .put(channels.toByte())
            .putInt(rate)
            .putInt(0)
            .putInt(0)
            .putInt(0)
            .put((11 shl 4 or 8).toByte()) // blocks of 2^8 = 256 and 2^11 = 2048 samples
            .put(1)
            .array()

    /** The Vorbis packets, each with its size before it in the bank. */
    fun packets(): List<ByteArray> {
        val from = data.duplicate().order(ByteOrder.LITTLE_ENDIAN)
        val packets = mutableListOf<ByteArray>()
        while (from.remaining() >= 2) {
            val size = from.getShort().toInt() and 0xFFFF
            if (size == 0) break // filler up to the end
            if (size > from.remaining()) throw IOException("The sound is cut off")
            packets += ByteArray(size).also { from.get(it) }
        }
        return packets
    }

    /** The samples of a sound that isn't packed. */
    fun plain(): ShortArray {
        val from = data.duplicate().order(ByteOrder.LITTLE_ENDIAN).asShortBuffer()
        val size = frames.toLong() * channels
        if (size > from.remaining()) throw IOException("The sound is cut off")
        return ShortArray(size.toInt()).also { from.get(it) }
    }

    companion object {
        private val MARK = "FSB5".toByteArray()
        private const val SHORT_START = 60
        private const val LONG_START = 64
        private const val PCM_16 = 2
        private const val VORBIS = 15
        private const val ABOUT_RATE = 2
        private const val ABOUT_VORBIS = 11
        private val RATES = listOf(8000, 11000, 11025, 16000, 22050, 24000, 32000, 44100, 48000)
        private val CHANNELS = listOf(1, 2, 6, 8)

        fun isOne(bytes: ByteArray): Boolean = bytes.size > MARK.size && MARK.indices.all { bytes[it] == MARK[it] }
    }
}
