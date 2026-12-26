@file:OptIn(kotlin.js.ExperimentalWasmJsInterop::class)

package io.github.ih8legal.hearthsounds.audio

import io.github.ih8legal.hearthsounds.data.IOException
import io.github.ih8legal.hearthsounds.data.putIntLE
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.await
import kotlin.js.JsAny
import kotlin.js.Promise

private external interface JsSamples : JsAny {
    val length: Int
    operator fun get(index: Int): Int
}

private external interface DecodedAudio : JsAny {
    val channels: Int
    val rate: Int
    val samples: JsSamples
    val buffer: JsAny
}

@JsFun("(size) => new Uint8Array(size)")
private external fun newAudioBytes(size: Int): JsAny

@JsFun("(bytes, index, value) => { bytes[index] = value; }")
private external fun setAudioByte(bytes: JsAny, index: Int, value: Int)

@JsFun(
    """async (bytes) => {
        const context = new AudioContext();
        try {
            const data = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
            const audio = await context.decodeAudioData(data);
            const channels = audio.numberOfChannels;
            const samples = new Int16Array(audio.length * channels);
            const planes = Array.from({ length: channels }, (_, channel) => audio.getChannelData(channel));
            for (let frame = 0; frame < audio.length; frame++) {
                for (let channel = 0; channel < channels; channel++) {
                    const value = Math.max(-1, Math.min(1, planes[channel][frame]));
                    samples[frame * channels + channel] = Math.round(value * 32767);
                }
            }
            return { channels, rate: audio.sampleRate, samples, buffer: audio };
        } finally {
            await context.close();
        }
    }"""
)
private external fun decodeBrowserAudio(bytes: JsAny): Promise<DecodedAudio>

/** A decoded browser sound keeps the AudioBuffer used by Web Audio alongside its shared PCM waveform. */
class BrowserLoadedSound(
    val pcm: Pcm,
    val audioBuffer: JsAny,
) : SoundClip {
    override val peaks: FloatArray = Waveform.peaks(pcm, SOUND_BARS)
    override val durationMs: Long = pcm.durationMs
}

/** Builds an Ogg Vorbis stream from the packets in an FMOD bank. */
object OggVorbis {
    private const val SERIAL = 0x48535453
    private const val BOS = 2
    private const val CONTINUED = 1
    private const val EOS = 4

    fun bytes(
        sound: GameSound,
        setup: ByteArray,
    ): ByteArray {
        val packets = listOf(sound.identification(), comment(), setup) + sound.packets()
        val output = ByteAccumulator()
        var sequence = 0
        for (packetIndex in packets.indices) {
            val packet = packets[packetIndex]
            val segments = packet.size / 255 + 1
            var segment = 0
            var offset = 0
            var firstPage = true
            while (segment < segments) {
                val lacing = mutableListOf<Int>()
                val payload = ByteAccumulator()
                while (lacing.size < 255 && segment < segments) {
                    val count = if (segment == segments - 1) packet.size - offset else 255
                    lacing += count
                    if (count > 0) payload.write(packet, offset, count)
                    offset += count
                    segment++
                }
                val complete = segment == segments
                var flags = if (firstPage && packetIndex == 0) BOS else 0
                if (!firstPage) flags = flags or CONTINUED
                if (packetIndex == packets.lastIndex && complete) flags = flags or EOS
                val granule =
                    when {
                        packetIndex < 3 -> 0L
                        packetIndex == packets.lastIndex && complete -> sound.frames.toLong()
                        else -> -1L
                    }
                output.write(page(lacing, payload.toByteArray(), granule, sequence++, flags))
                firstPage = false
            }
        }
        return output.toByteArray()
    }

    private fun comment(): ByteArray {
        val vendor = "Hearthsounds".encodeToByteArray()
        val out = ByteArray(7 + 4 + vendor.size + 4 + 1)
        out[0] = 3
        "vorbis".encodeToByteArray().copyInto(out, 1)
        out.putIntLE(7, vendor.size)
        vendor.copyInto(out, 11)
        out.putIntLE(11 + vendor.size, 0)
        out[out.lastIndex] = 1
        return out
    }

    private fun page(
        lacing: List<Int>,
        payload: ByteArray,
        granule: Long,
        sequence: Int,
        flags: Int,
    ): ByteArray {
        val header = ByteArray(27 + lacing.size)
        "OggS".encodeToByteArray().copyInto(header)
        header[4] = 0
        header[5] = flags.toByte()
        header.putLongLE(6, granule)
        header.putIntLE(14, SERIAL)
        header.putIntLE(18, sequence)
        header[26] = lacing.size.toByte()
        lacing.forEachIndexed { index, size -> header[27 + index] = size.toByte() }
        val result = header + payload
        result.putIntLE(22, checksum(result))
        return result
    }

    /** Ogg's non-reflected CRC-32, with the checksum field zero while it is calculated. */
    private fun checksum(page: ByteArray): Int {
        var crc = 0L
        for (byte in page) {
            crc = crc xor ((byte.toLong() and 0xFFL) shl 24)
            repeat(8) {
                crc =
                    if (crc and 0x80000000L != 0L) {
                        (crc shl 1) xor 0x04C11DB7L
                    } else {
                        crc shl 1
                    }
                crc = crc and 0xFFFFFFFFL
            }
        }
        return crc.toInt()
    }
}

/** Uses the browser's native Vorbis decoder. Safari supports this from 18.4 onward. */
object BrowserPcmDecoder {
    suspend fun decode(
        bytes: ByteArray,
        header: (Long) -> ByteArray?,
    ): BrowserLoadedSound {
        val sound = GameSound(bytes)
        val encoded =
            if (sound.header == null) {
                WavWriter.bytes(Pcm(sound.plain(), sound.channels, sound.rate))
            } else {
                val setup = header(sound.header) ?: throw IOException("Unknown Vorbis header ${sound.header}")
                OggVorbis.bytes(sound, setup)
            }
        return fromEncoded(encoded)
    }

    suspend fun fromPcm(pcm: Pcm): BrowserLoadedSound = fromEncoded(WavWriter.bytes(pcm))

    suspend fun fromWav(bytes: ByteArray): BrowserLoadedSound = fromEncoded(bytes)

    private suspend fun fromEncoded(encoded: ByteArray): BrowserLoadedSound {
        val input = newAudioBytes(encoded.size)
        encoded.forEachIndexed { index, byte -> setAudioByte(input, index, byte.toInt() and 0xFF) }
        val decoded =
            try {
                decodeBrowserAudio(input).await()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Throwable) {
                throw IOException("This browser couldn't decode the sound. Try again.", e)
            }
        val pcm = Pcm(ShortArray(decoded.samples.length) { decoded.samples[it].toShort() }, decoded.channels, decoded.rate)
        if (pcm.samples.isEmpty()) throw IOException("The sound is empty")
        return BrowserLoadedSound(pcm, decoded.buffer)
    }
}
private const val SOUND_BARS = 48

/** Small byte accumulator available on both Kotlin/Wasm and Android. */
private class ByteAccumulator {
    private val chunks = mutableListOf<ByteArray>()
    private var size = 0

    fun write(bytes: ByteArray) {
        chunks += bytes
        size += bytes.size
    }

    fun write(bytes: ByteArray, offset: Int, length: Int) {
        if (length == 0) return
        chunks += bytes.copyOfRange(offset, offset + length)
        size += length
    }

    fun toByteArray(): ByteArray {
        val result = ByteArray(size)
        var at = 0
        for (chunk in chunks) {
            chunk.copyInto(result, at)
            at += chunk.size
        }
        return result
    }
}

private fun ByteArray.putLongLE(at: Int, value: Long) {
    for (index in 0 until 8) this[at + index] = (value ushr (index * 8)).toByte()
}
