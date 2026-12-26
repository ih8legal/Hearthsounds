package io.github.ih8legal.hearthsounds.audio

import android.content.Context
import android.widget.Toast
import io.github.ih8legal.hearthsounds.resources.Res
import io.github.ih8legal.hearthsounds.resources.saved_to_phone
import io.github.ih8legal.hearthsounds.share.ShareRequest
import io.github.ih8legal.hearthsounds.share.ShareResult
import io.github.ih8legal.hearthsounds.share.ShareService
import io.github.ih8legal.hearthsounds.share.SharedSound
import io.github.ih8legal.hearthsounds.share.Sharing
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import org.jetbrains.compose.resources.getString

class AndroidSoundClip(internal val loaded: LoadedSound) : SoundClip {
    override val peaks: FloatArray get() = loaded.peaks
    override val durationMs: Long get() = loaded.durationMs
}
class AndroidSoundRepository(private val store: SoundStore) : SoundRepository {
    override suspend fun load(
        sound: io.github.ih8legal.hearthsounds.data.CardSound,
        index: io.github.ih8legal.hearthsounds.data.CardIndex,
    ): Result<AndroidSoundClip> = store.load(sound, index).map(::AndroidSoundClip)
}
class AndroidSoundPlayback(private val player: SoundPlayer, scope: CoroutineScope) : SoundPlayback {
    private val state = MutableStateFlow(player.playback.value?.let { PlaybackState(it.key, it.progress, it.playing) })
    override val playback: StateFlow<PlaybackState?> = state.asStateFlow()
    override val waiting: StateFlow<String?> = player.waiting
    init {
        scope.launch {
            player.playback.collect { current -> state.value = current?.let { PlaybackState(it.key, it.progress, it.playing) } }
        }
    }
    override suspend fun prepare(key: String, sound: SoundClip) {
        val loaded = (sound as? AndroidSoundClip)?.loaded ?: return
        player.prepare(key, loaded)
    }
    override fun want(key: String) = player.want(key)
    override fun forget(key: String) = player.forget(key)
    override fun toggle(key: String, sound: SoundClip): Boolean =
        (sound as? AndroidSoundClip)?.let { player.toggle(key, it.loaded) } ?: false
    override fun stop() = player.stop()
}
class AndroidShareService(private val sharing: Sharing, private val context: Context) : ShareService {
    override val supportsClip: Boolean = true
    private fun shared(request: ShareRequest): SharedSound {
        val loaded = (request.sound as? AndroidSoundClip)?.loaded ?: error("The Android sound isn't ready")
        return SharedSound(request.cardName, request.soundName, request.artUrl, loaded) { loaded }
    }
    override suspend fun shareClip(request: ShareRequest): ShareResult {
        sharing.send(context, sharing.clip(shared(request)))
        return ShareResult.SHARED
    }
    override suspend fun shareSound(request: ShareRequest): ShareResult {
        sharing.send(context, sharing.soundFile(shared(request)))
        return ShareResult.SHARED
    }
    override suspend fun saveSound(request: ShareRequest): ShareResult {
        val folder = sharing.save(sharing.soundFile(shared(request)))
        Toast.makeText(context, getString(Res.string.saved_to_phone, folder), Toast.LENGTH_LONG).show()
        return ShareResult.SAVED
    }
}
