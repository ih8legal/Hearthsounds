package io.github.ih8legal.hearthsounds

import android.app.Application
import coil3.ImageLoader
import coil3.PlatformContext
import coil3.SingletonImageLoader
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import coil3.request.crossfade
import io.github.ih8legal.hearthsounds.art.ArtList
import io.github.ih8legal.hearthsounds.art.ArtStore
import io.github.ih8legal.hearthsounds.art.OriginalArt
import io.github.ih8legal.hearthsounds.art.loadArt
import io.github.ih8legal.hearthsounds.audio.AndroidSoundPlayback
import io.github.ih8legal.hearthsounds.audio.AndroidSoundRepository
import io.github.ih8legal.hearthsounds.audio.AndroidShareService
import io.github.ih8legal.hearthsounds.audio.SoundPlayback
import io.github.ih8legal.hearthsounds.audio.SoundRepository
import io.github.ih8legal.hearthsounds.audio.SoundPlayer
import io.github.ih8legal.hearthsounds.audio.SoundStore
import io.github.ih8legal.hearthsounds.audio.Thuds
import io.github.ih8legal.hearthsounds.cards.CardPictures
import io.github.ih8legal.hearthsounds.cards.FrameList
import io.github.ih8legal.hearthsounds.cards.WholeCardFetcher
import io.github.ih8legal.hearthsounds.cards.WholeCardKeyer
import io.github.ih8legal.hearthsounds.data.AndroidCardIndexRepository
import io.github.ih8legal.hearthsounds.data.CardRepository
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.GameServers
import io.github.ih8legal.hearthsounds.data.PartStore
import io.github.ih8legal.hearthsounds.landing.LandingPictures
import io.github.ih8legal.hearthsounds.models.DiamondCards
import io.github.ih8legal.hearthsounds.models.ModelList
import io.github.ih8legal.hearthsounds.platform.CardIndexRepository
import io.github.ih8legal.hearthsounds.platform.HearthsoundsPlatform
import io.github.ih8legal.hearthsounds.ui.AndroidLibrarySettings
import io.github.ih8legal.hearthsounds.share.ShareService
import io.github.ih8legal.hearthsounds.share.Sharing
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.serialization.json.Json
import okhttp3.OkHttpClient
import java.io.File
import java.util.concurrent.TimeUnit

class App :
    Application(),
    SingletonImageLoader.Factory,
    HearthsoundsPlatform {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    private val client by lazy {
        OkHttpClient
            .Builder()
            .connectTimeout(CONNECT_SECONDS, TimeUnit.SECONDS)
            .addInterceptor { chain ->
                chain.proceed(
                    chain
                        .request()
                        .newBuilder()
                        .header("User-Agent", USER_AGENT)
                        .build(),
                )
            }.addInterceptor(OriginalArt)
            .build()
    }

    override val librarySettings by lazy { AndroidLibrarySettings(getSharedPreferences("library", MODE_PRIVATE)) }
    val repository by lazy { CardRepository({ assets.open("index.json") }, File(filesDir, "cards"), client) }
    private val gameServers by lazy { GameServers(client) }
    val sounds by lazy { SoundStore(cacheDir, gameServers, scope) }
    override val soundRepository: SoundRepository by lazy { AndroidSoundRepository(sounds) }
    override val cardList: CardIndexRepository by lazy { AndroidCardIndexRepository(repository) }
    private val gameParts by lazy { PartStore(File(cacheDir, "textures"), gameServers) }
    val art by lazy { ArtStore(lists { json.decodeFromString<ArtList>(it) }, gameParts, scope) }
    private val frames by lazy { lists { json.decodeFromString<FrameList>(it) } }
    val cards by lazy { CardPictures(frames, gameParts, { loadArt(this, it, whole = true) }, scope) }
    val landings by lazy { LandingPictures(frames, gameParts, scope) }
    val diamonds by lazy { DiamondCards(lists { json.decodeFromString<ModelList>(it) }, gameParts, cards, scope) }
    val player by lazy { SoundPlayer(this, scope) }
    override val soundPlayback: SoundPlayback by lazy { AndroidSoundPlayback(player, scope) }
    val thuds by lazy { Thuds(sounds) }
    val sharing by lazy { Sharing(this) }
    override val shareService: ShareService by lazy { AndroidShareService(sharing, this) }

    override fun artUrl(index: io.github.ih8legal.hearthsounds.data.CardIndex, cardId: String): String = index.artUrl(cardId)

    private fun <T> lists(read: (String) -> T) = DrawingLists(assets::open, File(cacheDir, "art"), client, read)

    override fun newImageLoader(context: PlatformContext): ImageLoader =
        ImageLoader
            .Builder(context)
            .components {
                add(OkHttpNetworkFetcherFactory(callFactory = { client }))
                add(WholeCardFetcher.Factory { cards })
                add(WholeCardKeyer())
            }.crossfade(true)
            .build()

    private companion object {
        val json = Json { ignoreUnknownKeys = true }

        /** Some networks silently block game servers. The next server shouldn't have to wait long for that. */
        const val CONNECT_SECONDS = 5L

        /** Tells the free services this app relies on who is asking. */
        const val USER_AGENT = "Hearthsounds/${BuildConfig.VERSION_NAME} (+https://github.com/ih8legal/Hearthsounds)"
    }
}
