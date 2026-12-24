package io.github.ih8legal.hearthsounds.audio

import android.os.SystemClock
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound
import io.github.ih8legal.hearthsounds.data.SoundSource
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection.HTTP_OK
import java.net.HttpURLConnection.HTTP_PARTIAL
import java.security.MessageDigest
import java.util.concurrent.ConcurrentHashMap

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
    private val client: OkHttpClient,
    private val scope: CoroutineScope,
) {
    private val originals = File(cacheDir, "sounds")
    private val decoded = File(cacheDir, "decoded")
    private val lock = Mutex()

    /** Least recently used first. */
    private val loads = LinkedHashMap<String, Deferred<LoadedSound>>(16, 0.75f, true)
    private val downloads = Semaphore(MAX_DOWNLOADS)

    /** When a server last failed to answer. */
    private val silentSince = ConcurrentHashMap<String, Long>()

    init {
        // WAVs are large and quick to make again, so they only live as long as the app does.
        scope.launch(Dispatchers.IO) { lock.withLock { if (loads.isEmpty()) decoded.deleteRecursively() } }
    }

    /** @param index the card list, which knows where each file may be */
    suspend fun load(
        sound: CardSound,
        index: CardIndex,
    ): Result<LoadedSound> {
        val key = sound.files.joinToString("+")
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
        // A sound can have several files, such as a voice over a roar. If no server has one, play the others.
        var missing: IOException? = null
        val parts =
            sound.files.mapNotNull { file ->
                try {
                    part(file, index)
                } catch (e: NotOnServer) {
                    missing = e
                    null
                }
            }
        if (parts.isEmpty()) throw missing ?: IOException("This sound has no files")
        val pcm = PcmMixer.mix(parts)
        decoded.mkdirs()
        val wav = File(decoded, sha1(key) + ".wav")
        WavWriter.write(pcm, wav)
        return LoadedSound(wav, Waveform.peaks(pcm, WAVE_BARS), pcm.durationMs)
    }

    /** One file's audio, from the phone or else from the first server that has it in good order. */
    private suspend fun part(
        name: String,
        index: CardIndex,
    ): Pcm {
        val header = { checksum: Long -> index.game?.header(checksum) }
        val file = File(originals, sha1(name))
        if (file.length() > 0) {
            try {
                return PcmDecoder.decode(file, header)
            } catch (_: IOException) {
                file.delete() // It can't be read, so get it again.
            }
        }
        originals.mkdirs()
        var problem: IOException = NotOnServer("Nowhere to load $name from")
        val left = index.soundSources(name).toMutableList()
        while (left.isNotEmpty()) {
            val new = File.createTempFile("new", null, originals)
            try {
                downloads.withPermit {
                    // Choose only now: while this waited, another sound may have found that a server doesn't answer.
                    val source = left.minBy { isSilent(it.server) }
                    left -= source
                    download(source, new)
                }
                // If the phone can't keep it, it is only downloaded again next time.
                return PcmDecoder.decode(new, header).also { new.renameTo(file) }
            } catch (e: IOException) {
                // "Couldn't reach the server" says more than "not there", so it wins.
                if (problem is NotOnServer) problem = e
            } finally {
                new.delete()
            }
        }
        throw problem
    }

    /** Servers that didn't answer lately are tried last, so a network that blocks one doesn't slow down every sound. */
    private fun isSilent(server: String): Boolean =
        silentSince[server]?.let { SystemClock.elapsedRealtime() - it < SILENT_MS } ?: false

    private val SoundSource.server get() = url.toHttpUrl().host

    private fun download(
        source: SoundSource,
        file: File,
    ) {
        val place = source.place
        val part = place?.range?.let { "${it.first}-${it.last}" }
        val request = Request.Builder().url(source.url)
        if (part != null) request.header("Range", "bytes=$part")
        try {
            client.newCall(request.build()).execute().use { response ->
                if (response.code in NOT_FOUND) throw NotOnServer("${source.url} answered ${response.code}")
                // A server that ignores the range would send everything around the sound too, which can be over 50 MB.
                val sent = response.header("Content-Range").orEmpty()
                val right = if (part == null) response.code == HTTP_OK else response.code == HTTP_PARTIAL && "bytes $part/" in sent
                if (!right) throw IOException("${source.url} answered ${response.code} $sent")
                if (place == null) {
                    file.outputStream().use { response.body.byteStream().copyTo(it) }
                } else {
                    val size = place.range.last - place.range.first + 1
                    file.writeBytes(place.unpack(response.body.source().readByteArray(size)))
                }
            }
            silentSince.remove(source.server)
        } catch (e: IOException) {
            if (e !is NotOnServer) silentSince[source.server] = SystemClock.elapsedRealtime()
            throw e
        }
    }

    private fun sha1(text: String): String =
        MessageDigest.getInstance("SHA-1").digest(text.toByteArray()).joinToString("") { "%02x".format(it) }

    private class NotOnServer(
        message: String,
    ) : IOException(message)

    companion object {
        const val WAVE_BARS = 48
        private const val MAX_DOWNLOADS = 3
        private const val MAX_DECODED = 150
        private const val SILENT_MS = 5 * 60_000L

        /** Firestone's server answers 403 for files it doesn't have. */
        private val NOT_FOUND = setOf(403, 404, 410)
    }
}
