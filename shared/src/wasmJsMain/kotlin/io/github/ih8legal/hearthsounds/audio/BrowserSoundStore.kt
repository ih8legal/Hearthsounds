package io.github.ih8legal.hearthsounds.audio

import io.github.ih8legal.hearthsounds.data.BrowserCache
import io.github.ih8legal.hearthsounds.data.browserSha1
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound
import io.github.ih8legal.hearthsounds.data.GameServers
import io.github.ih8legal.hearthsounds.data.Loads
import io.github.ih8legal.hearthsounds.data.NotOnServer
import io.github.ih8legal.hearthsounds.data.SoundStart
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit

/** Browser sound store: the relay's byte ranges persist in Cache Storage, while decoded buffers stay in memory. */
class BrowserSoundStore(
    private val servers: GameServers,
    scope: CoroutineScope,
) : SoundRepository {
    private val parts = Loads<String, Pcm>(scope, most = 0)
    private val sounds =
        Loads<String, BrowserLoadedSound>(
            scope,
            most = MAX_MEMORY_BYTES,
            size = { it.pcm.samples.size * 2L },
        )
    private val making = Semaphore(MAX_AT_ONCE)
    private val cache = BrowserCache("hearthsounds-sounds")

    override suspend fun load(
        sound: CardSound,
        index: CardIndex,
    ): Result<BrowserLoadedSound> {
        val signature = sound.files.joinToString("|") { file ->
            val start = sound.starts[file]
            listOf(file, start?.seconds.toString(), start?.volume.toString(), start?.lasts.toString()).joinToString(":")
        }
        val key = browserSha1(signature.encodeToByteArray())
        val result = runCatching { sounds.get(key) { make(sound, index, key) } }
        currentCoroutineContext().ensureActive()
        return result
    }

    private suspend fun make(
        sound: CardSound,
        index: CardIndex,
        key: String,
    ): BrowserLoadedSound {
        val cacheKey = "decoded/$key.wav"
        val saved = runCatching { cache.get(cacheKey) }.getOrNull()
        if (saved != null) {
            try {
                return BrowserPcmDecoder.fromWav(saved)
            } catch (_: Exception) {
                runCatching { cache.delete(cacheKey) }
            }
        }
        val loaded =
            coroutineScope {
                sound.files.map { file ->
                    async {
                        runCatching {
                            parts.get(file) {
                                making.withPermit { part(file, index) }
                            }
                        }
                    }
                }.awaitAll()
            }
        // A sound can contain several files, such as a voice over a roar. Play the ones that exist.
        val missing = loaded.mapNotNull { it.exceptionOrNull() as? NotOnServer }
        if (missing.size == loaded.size) throw missing.firstOrNull() ?: NotOnServer("This sound has no files")
        val together =
            (sound.files zip loaded)
                .filter { (_, part) -> part.exceptionOrNull() !is NotOnServer }
                .map { (file, part) -> part.getOrThrow() to (sound.starts[file] ?: SoundStart()) }
        val wav = WavWriter.bytes(PcmMixer.mix(together))
        runCatching { cache.put(cacheKey, wav) }
        return BrowserPcmDecoder.fromWav(wav)
    }

    private suspend fun part(
        file: String,
        index: CardIndex,
    ): Pcm {
        val place = index.game.place(file) ?: throw NotOnServer("The list doesn't say where $file is")
        val bytes = servers.fetch(index.game.servers, place) { it }
        return BrowserPcmDecoder.decode(bytes, index.game::header).pcm
    }

    private companion object {
        const val MAX_AT_ONCE = 6
        const val MAX_MEMORY_BYTES = 60_000_000L
    }
}
