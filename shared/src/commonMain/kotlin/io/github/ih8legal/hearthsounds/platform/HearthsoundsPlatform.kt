package io.github.ih8legal.hearthsounds.platform

import androidx.compose.runtime.staticCompositionLocalOf
import io.github.ih8legal.hearthsounds.audio.SoundPlayback
import io.github.ih8legal.hearthsounds.audio.SoundRepository
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.share.ShareService
import io.github.ih8legal.hearthsounds.ui.LibrarySettings

interface CardIndexRepository {
    suspend fun load(): Result<CardIndex>
    suspend fun refresh(current: CardIndex): CardIndex?
}
interface HearthsoundsPlatform {
    val cardList: CardIndexRepository
    val soundRepository: SoundRepository
    val soundPlayback: SoundPlayback
    val shareService: ShareService
    val librarySettings: LibrarySettings
    fun artUrl(index: CardIndex, cardId: String): String
}
val LocalHearthsounds = staticCompositionLocalOf<HearthsoundsPlatform> {
    error("Hearthsounds platform services weren't provided")
}
