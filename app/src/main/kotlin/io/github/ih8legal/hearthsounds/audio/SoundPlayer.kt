package io.github.ih8legal.hearthsounds.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.io.IOException

/** What is playing or paused. [progress] runs from 0 to 1. */
data class Playback(
    val key: String,
    val progress: Float,
    val playing: Boolean,
)

/** Plays one sound at a time. Call it from the main thread. */
class SoundPlayer(
    context: Context,
    private val scope: CoroutineScope,
) {
    private val attributes =
        AudioAttributes
            .Builder()
            .setUsage(AudioAttributes.USAGE_MEDIA)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
            .build()
    private val audio = context.getSystemService(AudioManager::class.java)
    private val focus =
        AudioFocusRequest
            .Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
            .setAudioAttributes(attributes)
            .setOnAudioFocusChangeListener { change ->
                if (change == AudioManager.AUDIOFOCUS_LOSS || change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) pause()
            }
            .build()

    private val state = MutableStateFlow<Playback?>(null)
    val playback: StateFlow<Playback?> = state.asStateFlow()

    private var player: MediaPlayer? = null
    private var ticker: Job? = null

    /** Plays the sound, pauses it if it is playing, or carries on if it is paused. */
    fun toggle(
        key: String,
        sound: LoadedSound,
    ) {
        val current = state.value
        when {
            current?.key != key -> start(key, sound)
            current.playing -> pause()
            else -> resume()
        }
    }

    fun stop() {
        ticker?.cancel()
        player?.release()
        player = null
        state.value = null
        audio.abandonAudioFocusRequest(focus)
    }

    private fun start(
        key: String,
        sound: LoadedSound,
    ) {
        stop()
        val next = MediaPlayer()
        try {
            next.setAudioAttributes(attributes)
            next.setDataSource(sound.wav.path)
            next.setOnCompletionListener { stop() }
            next.setOnErrorListener { _, _, _ ->
                stop()
                true
            }
            next.prepare()
        } catch (_: IOException) {
            // Android cleared the file to free space. Opening the card again makes a new one.
            next.release()
            return
        }
        player = next
        state.value = Playback(key, 0f, playing = true)
        resume()
    }

    private fun resume() {
        val player = player ?: return
        audio.requestAudioFocus(focus)
        player.start()
        state.value = state.value?.copy(playing = true)
        ticker?.cancel()
        ticker =
            scope.launch {
                while (isActive && player.isPlaying) {
                    val progress = player.currentPosition.toFloat() / player.duration.coerceAtLeast(1)
                    state.value = state.value?.copy(progress = progress.coerceIn(0f, 1f))
                    delay(TICK_MS)
                }
            }
    }

    private fun pause() {
        ticker?.cancel()
        player?.takeIf { it.isPlaying }?.pause()
        state.value = state.value?.copy(playing = false)
    }

    private companion object {
        const val TICK_MS = 33L
    }
}
