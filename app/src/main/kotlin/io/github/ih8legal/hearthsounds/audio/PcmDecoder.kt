package io.github.ih8legal.hearthsounds.audio

import android.media.AudioFormat
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** Decodes a whole sound with Android's own decoders. */
object PcmDecoder {
    private const val TIMEOUT_US = 10_000L

    /**
     * @param header finds a Vorbis header by its checksum, for sounds in the game's own format
     * @throws IOException if the sound can't be read, whatever the reason
     */
    fun decode(
        file: File,
        header: (Long) -> ByteArray?,
    ): Pcm =
        try {
            val bytes = file.readBytes()
            val pcm = if (GameSound.isOne(bytes)) decode(GameSound(bytes), header) else decodeFile(file)
            if (pcm.samples.isEmpty()) throw IOException("The sound is empty")
            pcm
        } catch (e: RuntimeException) {
            // This is how Android's decoders report a damaged sound.
            throw IOException("Can't read ${file.name}", e)
        }

    private fun decode(
        sound: GameSound,
        header: (Long) -> ByteArray?,
    ): Pcm {
        if (sound.header == null) return Pcm(sound.plain(), sound.channels, sound.rate)
        val codes = header(sound.header) ?: throw IOException("Unknown Vorbis header ${sound.header}")
        val packets = sound.packets()
        val format = MediaFormat.createAudioFormat(MediaFormat.MIMETYPE_AUDIO_VORBIS, sound.rate, sound.channels)
        format.setByteBuffer("csd-0", ByteBuffer.wrap(sound.identification()))
        format.setByteBuffer("csd-1", ByteBuffer.wrap(codes))
        format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, (packets.maxOfOrNull { it.size } ?: 0) + Int.SIZE_BYTES)
        var next = 0
        val pcm =
            run(format) { buffer ->
                packets.getOrNull(next)?.let {
                    // Android wants to know how many samples each packet adds. -1 leaves it to the decoder.
                    buffer.put(it).putInt(-1)
                    Packet(it.size + Int.SIZE_BYTES, next++ * TIMEOUT_US)
                }
            }
        // The last packet can hold a few samples more than the sound.
        val size = minOf(pcm.samples.size, sound.frames * pcm.channels)
        return Pcm(pcm.samples.copyOf(size), pcm.channels, pcm.sampleRate)
    }

    private fun decodeFile(file: File): Pcm {
        val extractor = MediaExtractor()
        try {
            extractor.setDataSource(file.path)
            val track =
                (0 until extractor.trackCount).firstOrNull {
                    extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true
                } ?: throw IOException("No audio in ${file.name}")
            extractor.selectTrack(track)
            return run(extractor.getTrackFormat(track)) { buffer ->
                val size = extractor.readSampleData(buffer, 0)
                if (size < 0) null else Packet(size, extractor.sampleTime).also { extractor.advance() }
            }
        } finally {
            extractor.release()
        }
    }

    private class Packet(
        val size: Int,
        val timeUs: Long,
    )

    /** Runs a whole sound through a decoder. [next] fills a buffer with the next packet, or returns null at the end. */
    private fun run(
        input: MediaFormat,
        next: (ByteBuffer) -> Packet?,
    ): Pcm {
        val codec = MediaCodec.createDecoderByType(checkNotNull(input.getString(MediaFormat.KEY_MIME)))
        try {
            codec.configure(input, null, null, 0)
            codec.start()
            return drain(codec, input, next)
        } finally {
            codec.release()
        }
    }

    private fun drain(
        codec: MediaCodec,
        input: MediaFormat,
        next: (ByteBuffer) -> Packet?,
    ): Pcm {
        val out = ByteArrayOutputStream()
        val info = MediaCodec.BufferInfo()
        var format = input
        var inputDone = false
        while (true) {
            if (!inputDone) {
                val index = codec.dequeueInputBuffer(TIMEOUT_US)
                if (index >= 0) {
                    val packet = next(checkNotNull(codec.getInputBuffer(index)))
                    if (packet == null) {
                        codec.queueInputBuffer(index, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                        inputDone = true
                    } else {
                        codec.queueInputBuffer(index, 0, packet.size, packet.timeUs, 0)
                    }
                }
            }
            val index = codec.dequeueOutputBuffer(info, TIMEOUT_US)
            if (index == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                format = codec.outputFormat
            } else if (index >= 0) {
                val bytes = ByteArray(info.size)
                checkNotNull(codec.getOutputBuffer(index)).apply { position(info.offset) }.get(bytes)
                out.write(bytes)
                codec.releaseOutputBuffer(index, false)
                if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) break
            }
        }
        val channels = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
        val rate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE)
        val bytes = ByteBuffer.wrap(out.toByteArray()).order(ByteOrder.nativeOrder())
        val encoding = format.getInteger(MediaFormat.KEY_PCM_ENCODING, AudioFormat.ENCODING_PCM_16BIT)
        val samples =
            if (encoding == AudioFormat.ENCODING_PCM_FLOAT) {
                val floats = bytes.asFloatBuffer()
                ShortArray(floats.remaining()) { (floats[it].coerceIn(-1f, 1f) * Short.MAX_VALUE).toInt().toShort() }
            } else {
                val shorts = bytes.asShortBuffer()
                ShortArray(shorts.remaining()).also(shorts::get)
            }
        return Pcm(samples, channels, rate)
    }
}
