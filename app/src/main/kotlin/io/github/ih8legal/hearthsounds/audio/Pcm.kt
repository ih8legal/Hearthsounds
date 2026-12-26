package io.github.ih8legal.hearthsounds.audio

import io.github.ih8legal.hearthsounds.data.SoundStart
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.roundToInt
import kotlin.math.sqrt

/** Decoded 16-bit audio, with the channels interleaved. */
class Pcm(
    val samples: ShortArray,
    val channels: Int,
    val sampleRate: Int,
) {
    val frames: Int get() = samples.size / channels
    val durationMs: Long get() = frames * 1000L / sampleRate
}

object PcmMixer {
    /** In seconds. */
    private const val FADES = 0.25f

    /**
     * Plays several sounds together as one, which is only turned down if it would clip. Nobody has to wait for the first
     * one.
     */
    fun mix(sounds: List<Pair<Pcm, SoundStart>>): Pcm {
        require(sounds.isNotEmpty())
        sounds.singleOrNull()?.let { (pcm, start) -> if (start.volume == 1f && start.lasts == null) return pcm }
        val rate = sounds.maxOf { it.first.sampleRate }
        val channels = sounds.maxOf { it.first.channels }
        val first = sounds.minOf { it.second.seconds }
        val aligned =
            sounds.map { (pcm, start) ->
                val waits = ((start.seconds - first) * rate).roundToInt() * channels
                val samples = resample(pcm, rate, channels)
                Triple(start.lasts?.let { samples.until((it * rate).roundToInt(), channels, rate) } ?: samples, waits, start.volume)
            }
        val sum = IntArray(aligned.maxOf { (samples, waits) -> samples.size + waits })
        for ((samples, waits, volume) in aligned) {
            for (i in samples.indices) sum[waits + i] += (samples[i] * volume).toInt()
        }
        val loudest = sum.maxOfOrNull(::abs) ?: 0
        val divisor = max(loudest, Short.MAX_VALUE.toInt())
        return Pcm(ShortArray(sum.size) { (sum[it].toLong() * Short.MAX_VALUE / divisor).toShort() }, channels, rate)
    }

    /** The start of a sound. It isn't cut off, but gets quieter until it is over. */
    private fun ShortArray.until(
        frames: Int,
        channels: Int,
        rate: Int,
    ): ShortArray {
        if (frames * channels >= size) return this
        val fades = (rate * FADES).toInt().coerceIn(1, frames.coerceAtLeast(1))
        return ShortArray(frames * channels) { (this[it] * ((frames - it / channels).toFloat() / fades).coerceAtMost(1f)).toInt().toShort() }
    }

    private fun resample(
        pcm: Pcm,
        rate: Int,
        channels: Int,
    ): ShortArray {
        if (pcm.sampleRate == rate && pcm.channels == channels) return pcm.samples
        val frames = (pcm.frames.toLong() * rate / pcm.sampleRate).toInt()
        val out = ShortArray(frames * channels)
        for (frame in 0 until frames) {
            val position = frame.toDouble() * pcm.sampleRate / rate
            val before = position.toInt().coerceAtMost(pcm.frames - 1)
            val after = (before + 1).coerceAtMost(pcm.frames - 1)
            val part = position - before
            for (channel in 0 until channels) {
                val from = channel.coerceAtMost(pcm.channels - 1)
                val a = pcm.samples[before * pcm.channels + from]
                val b = pcm.samples[after * pcm.channels + from]
                out[frame * channels + channel] = (a + (b - a) * part).toInt().toShort()
            }
        }
        return out
    }
}

object Waveform {
    /** Loudness of [bars] equal slices, from 0 to 1, where the loudest slice is 1. */
    fun peaks(
        pcm: Pcm,
        bars: Int,
    ): FloatArray {
        val out = FloatArray(bars)
        val size = pcm.samples.size
        if (size == 0) return out
        for (bar in 0 until bars) {
            val from = (bar.toLong() * size / bars).toInt()
            val to = max(from + 1, ((bar + 1L) * size / bars).toInt()).coerceAtMost(size)
            var sum = 0.0
            for (i in from until to) sum += pcm.samples[i].toDouble() * pcm.samples[i]
            out[bar] = if (to > from) sqrt(sum / (to - from)).toFloat() else 0f
        }
        val loudest = out.max()
        if (loudest > 0f) for (i in out.indices) out[i] /= loudest
        return out
    }
}

object WavWriter {
    private const val HEADER_BYTES = 44

    fun write(
        pcm: Pcm,
        file: File,
    ) {
        val dataBytes = pcm.samples.size * 2
        val frameBytes = pcm.channels * 2
        val buffer = ByteBuffer.allocate(HEADER_BYTES + dataBytes).order(ByteOrder.LITTLE_ENDIAN)
        buffer.put("RIFF".toByteArray()).putInt(HEADER_BYTES - 8 + dataBytes).put("WAVE".toByteArray())
        buffer.put("fmt ".toByteArray()).putInt(16).putShort(1).putShort(pcm.channels.toShort())
        buffer.putInt(pcm.sampleRate).putInt(pcm.sampleRate * frameBytes)
        buffer.putShort(frameBytes.toShort()).putShort(16)
        buffer.put("data".toByteArray()).putInt(dataBytes)
        buffer.asShortBuffer().put(pcm.samples)
        file.writeBytes(buffer.array())
    }
}
