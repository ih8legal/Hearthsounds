package io.github.ih8legal.hearthsounds.audio

import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound
import io.github.ih8legal.hearthsounds.data.GameFiles
import io.github.ih8legal.hearthsounds.data.GameServers
import io.github.ih8legal.hearthsounds.data.Loads
import io.github.ih8legal.hearthsounds.data.NotOnServer
import io.github.ih8legal.hearthsounds.data.SoundStart
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import java.io.File
import java.io.IOException
import java.security.MessageDigest

/** A sound that is ready to play, draw and share. */
class LoadedSound(
    val wav: File,
    val peaks: FloatArray,
    val durationMs: Long,
)

/**
 * Downloads a sound's files, keeps the originals on the phone, and makes one WAV from them.
 * Loading the same sound twice at once does the work once.
 */
class SoundStore(
    cacheDir: File,
    private val servers: GameServers,
    private val scope: CoroutineScope,
) {
    private val originals = File(cacheDir, "sounds")
    private val decoded = File(cacheDir, "decoded")
    private val lock = Mutex()

    /** Files that are being loaded. Several of a card's sounds can have the same one in them. */
    private val running = Loads<String, Pcm>(scope, most = 0)

    /** Android 11 refuses to open more than a few decoders at the same time. */
    private val making = Semaphore(MAX_AT_ONCE)

    /** Least recently used first. */
    private val loads = LinkedHashMap<String, Deferred<LoadedSound>>(16, 0.75f, true)

    init {
        // WAVs are large and quick to make again, so they only live as long as the app does.
        scope.launch(Dispatchers.IO) { lock.withLock { if (loads.isEmpty()) decoded.deleteRecursively() } }
    }

    /** @param index the card list, which knows where each file is */
    suspend fun load(
        sound: CardSound,
        index: CardIndex,
    ): Result<LoadedSound> {
        val key = sound.files.joinToString("+") { it + (sound.starts[it] ?: "") }
        val load =
            lock.withLock {
                loads[key]?.takeIf(::isUsable)
                    ?: scope.async(Dispatchers.IO) { make(key, sound, index) }.also {
                        loads[key] = it
                        trim()
                    }
            }
        val result = runCatching { load.await() }
        currentCoroutineContext().ensureActive()
        return result
    }

    @OptIn(ExperimentalCoroutinesApi::class)
    private fun isUsable(load: Deferred<LoadedSound>): Boolean =
        !load.isCompleted || (load.getCompletionExceptionOrNull() == null && load.getCompleted().wav.exists())

    @OptIn(ExperimentalCoroutinesApi::class)
    private fun trim() {
        val old = loads.entries.iterator()
        while (loads.size > MAX_DECODED && old.hasNext()) {
            val load = old.next().value
            if (!load.isCompleted) continue
            if (load.getCompletionExceptionOrNull() == null) load.getCompleted().wav.delete()
            old.remove()
        }
    }

    private suspend fun make(
        key: String,
        sound: CardSound,
        index: CardIndex,
    ): LoadedSound {
        val loaded =
            coroutineScope {
                sound.files
                    .map { file -> async { runCatching { running.get(file) { making.withPermit { part(file, index.game) } } } } }
                    .awaitAll()
            }
        // A sound can have several files, such as a voice over a roar. If no server has one, play the others.
        val missing = loaded.mapNotNull { it.exceptionOrNull() as? NotOnServer }
        if (missing.size == loaded.size) throw missing.firstOrNull() ?: IOException("This sound has no files")
        val parts =
            (sound.files zip loaded)
                .filter { (_, part) -> part.exceptionOrNull() !is NotOnServer }
                .map { (file, part) -> part.getOrThrow() to (sound.starts[file] ?: SoundStart()) }
        val pcm = PcmMixer.mix(parts)
        decoded.mkdirs()
        val wav = File(decoded, sha1(key) + ".wav")
        WavWriter.write(pcm, wav)
        return LoadedSound(wav, Waveform.peaks(pcm, WAVE_BARS), pcm.durationMs)
    }

    /** One file's audio, from the phone or else from the first server that has it in good order. */
    private suspend fun part(
        name: String,
        game: GameFiles,
    ): Pcm {
        val file = File(originals, sha1(name))
        if (file.length() > 0) {
            try {
                return PcmDecoder.decode(file, game::header)
            } catch (_: IOException) {
                file.delete() // It can't be read, so get it again.
            }
        }
        val place = game.place(name) ?: throw NotOnServer("The list doesn't say where $name is")
        originals.mkdirs()
        return servers.fetch(game.servers, place) { bytes ->
            val new = File.createTempFile("new", null, originals)
            try {
                new.writeBytes(bytes)
                // If the phone can't keep it, it is only downloaded again next time.
                PcmDecoder.decode(new, game::header).also { new.renameTo(file) }
            } finally {
                new.delete()
            }
        }
    }

    private fun sha1(text: String): String =
        MessageDigest.getInstance("SHA-1").digest(text.toByteArray()).joinToString("") { "%02x".format(it) }

    companion object {
        const val WAVE_BARS = 48
        private const val MAX_AT_ONCE = 6
        private const val MAX_DECODED = 150
    }
}
