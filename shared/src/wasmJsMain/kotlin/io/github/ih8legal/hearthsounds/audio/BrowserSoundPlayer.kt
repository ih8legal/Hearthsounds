@file:OptIn(kotlin.js.ExperimentalWasmJsInterop::class)

package io.github.ih8legal.hearthsounds.audio

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlin.js.JsAny

@JsFun("() => new AudioContext()")
private external fun newAudioContext(): JsAny

@JsFun("(context) => context.currentTime")
private external fun audioTime(context: JsAny): Double

@JsFun("(context) => { context.resume().catch(() => {}); }")
private external fun resumeAudio(context: JsAny)

@JsFun(
    """(context, buffer) => {
        const source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(context.destination);
        return source;
    }"""
)
private external fun newAudioSource(context: JsAny, buffer: JsAny): JsAny

@JsFun("(source, offset) => source.start(0, offset)")
private external fun startAudioSource(source: JsAny, offset: Double)

@JsFun("(source) => { try { source.stop(); } catch (_) {} }")
private external fun stopAudioSource(source: JsAny)

/** Plays one sound at a time with Web Audio. The play/resume call is made synchronously from the user's tap. */
class BrowserSoundPlayer(
    private val scope: CoroutineScope,
) : SoundPlayback {
    private val state = MutableStateFlow<PlaybackState?>(null)
    override val playback: StateFlow<PlaybackState?> = state.asStateFlow()

    private val waitingState = MutableStateFlow<String?>(null)
    override val waiting: StateFlow<String?> = waitingState.asStateFlow()

    private var context: JsAny? = null
    private var ready: Pair<String, BrowserLoadedSound>? = null
    private var currentKey: String? = null
    private var currentSound: BrowserLoadedSound? = null
    private var source: JsAny? = null
    private var offset = 0.0
    private var startedAt = 0.0
    private var ticker: Job? = null

    override suspend fun prepare(key: String, sound: SoundClip) {
        val loaded = sound as? BrowserLoadedSound ?: return
        ready = key to loaded
    }

    override fun want(key: String) {
        waitingState.value = key
    }

    override fun forget(key: String) {
        if (waitingState.value == key) waitingState.value = null
        if (ready?.first == key) ready = null
        if (currentKey == key) end()
    }

    override fun toggle(key: String, sound: SoundClip): Boolean {
        waitingState.value = null
        val current = state.value
        return when {
            current?.key != key -> start(key, ready?.takeIf { it.first == key }?.second ?: (sound as? BrowserLoadedSound ?: return false))
            current.playing -> pause()
            else -> resume()
        }
    }

    override fun stop() {
        waitingState.value = null
        ready = null
        end()
    }

    private fun start(key: String, sound: BrowserLoadedSound): Boolean {
        end()
        currentKey = key
        currentSound = sound
        offset = 0.0
        return resume()
    }

    private fun resume(): Boolean {
        val key = currentKey ?: return false
        val sound = currentSound ?: return false
        return try {
            val audio = context ?: newAudioContext().also { context = it }
            resumeAudio(audio)
            val duration = sound.durationMs.coerceAtLeast(1)
            if (offset * 1000 >= duration) offset = 0.0
            val playing = newAudioSource(audio, sound.audioBuffer)
            startAudioSource(playing, offset)
            source = playing
            startedAt = audioTime(audio)
            state.value = PlaybackState(key, (offset * 1000 / duration).toFloat().coerceIn(0f, 1f), playing = true)
            ticker?.cancel()
            ticker =
                scope.launch {
                    while (isActive) {
                        delay(TICK_MS)
                        val elapsed = offset + (audioTime(audio) - startedAt)
                        val progress = (elapsed * 1000 / duration).toFloat().coerceIn(0f, 1f)
                        if (progress >= 1f) {
                            end()
                            break
                        }
                        state.value = state.value?.copy(progress = progress)
                    }
                }
            true
        } catch (_: Throwable) {
            end()
            false
        }
    }

    private fun pause(): Boolean {
        val audio = context ?: return false
        val current = state.value ?: return false
        offset += (audioTime(audio) - startedAt).coerceAtLeast(0.0)
        ticker?.cancel()
        source?.let(::stopAudioSource)
        source = null
        state.value = current.copy(progress = (offset * 1000 / (currentSound?.durationMs?.coerceAtLeast(1) ?: 1)).toFloat().coerceIn(0f, 1f), playing = false)
        return true
    }

    private fun end() {
        ticker?.cancel()
        ticker = null
        source?.let(::stopAudioSource)
        source = null
        currentKey = null
        currentSound = null
        offset = 0.0
        state.value = null
    }

    private companion object {
        const val TICK_MS = 33L
    }
}
