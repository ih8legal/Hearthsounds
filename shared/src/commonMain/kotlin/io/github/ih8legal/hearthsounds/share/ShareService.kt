package io.github.ih8legal.hearthsounds.share

import io.github.ih8legal.hearthsounds.audio.SoundClip

data class ShareRequest(val cardName: String, val soundName: String, val artUrl: String, val sound: SoundClip)
enum class ShareResult { SHARED, SAVED, DOWNLOADED, CANCELLED }
interface ShareService {
    val supportsClip: Boolean
    suspend fun shareClip(request: ShareRequest): ShareResult
    suspend fun shareSound(request: ShareRequest): ShareResult
    suspend fun saveSound(request: ShareRequest): ShareResult
}
