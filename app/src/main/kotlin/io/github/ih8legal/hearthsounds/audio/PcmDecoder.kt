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

/** Decodes a whole audio file with Android's own decoders. */
object PcmDecoder {
    private const val TIMEOUT_US = 10_000L

    fun decode(file: File): Pcm {
        val extractor = MediaExtractor()
        try {
            extractor.setDataSource(file.path)
            val track =
                (0 until extractor.trackCount).firstOrNull {
                    extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true
                } ?: throw IOException("No audio in ${file.name}")
            extractor.selectTrack(track)
            val format = extractor.getTrackFormat(track)
            val codec = MediaCodec.createDecoderByType(checkNotNull(format.getString(MediaFormat.KEY_MIME)))
            try {
                codec.configure(format, null, null, 0)
                codec.start()
                return drain(extractor, codec, format)
            } finally {
                codec.release()
            }
        } finally {
            extractor.release()
        }
    }

    private fun drain(
        extractor: MediaExtractor,
        codec: MediaCodec,
        inputFormat: MediaFormat,
    ): Pcm {
        val out = ByteArrayOutputStream()
        val info = MediaCodec.BufferInfo()
        var format = inputFormat
        var inputDone = false
        while (true) {
            if (!inputDone) {
                val index = codec.dequeueInputBuffer(TIMEOUT_US)
                if (index >= 0) {
                    val size = extractor.readSampleData(checkNotNull(codec.getInputBuffer(index)), 0)
                    if (size < 0) {
                        codec.queueInputBuffer(index, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                        inputDone = true
                    } else {
                        codec.queueInputBuffer(index, 0, size, extractor.sampleTime, 0)
                        extractor.advance()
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
        if (samples.isEmpty()) throw IOException("The sound is empty")
        return Pcm(samples, channels, rate)
    }
}
