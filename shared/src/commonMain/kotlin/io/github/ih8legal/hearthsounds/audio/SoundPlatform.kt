package io.github.ih8legal.hearthsounds.audio

import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound
import kotlinx.coroutines.flow.StateFlow

interface SoundClip {
    val peaks: FloatArray
    val durationMs: Long
}
data class PlaybackState(val key: String, val progress: Float, val playing: Boolean)
interface SoundRepository {
    suspend fun load(sound: CardSound, index: CardIndex): Result<SoundClip>
}
interface SoundPlayback {
    val playback: StateFlow<PlaybackState?>
    val waiting: StateFlow<String?>
    suspend fun prepare(key: String, sound: SoundClip)
    fun want(key: String)
    fun forget(key: String)
    fun toggle(key: String, sound: SoundClip): Boolean
    fun stop()
}
