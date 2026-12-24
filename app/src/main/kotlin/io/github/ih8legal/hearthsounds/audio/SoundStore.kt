package io.github.ih8legal.hearthsounds.audio

import io.github.ih8legal.hearthsounds.data.CardSound
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import okhttp3.OkHttpClient
import okhttp3.Request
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
    private val client: OkHttpClient,
    private val scope: CoroutineScope,
) {
    private val originals = File(cacheDir, "sounds")
    private val decoded = File(cacheDir, "decoded")
    private val lock = Mutex()
    private val loads = HashMap<String, Deferred<LoadedSound>>()
    private val downloads = Semaphore(MAX_DOWNLOADS)

    init {
        // WAVs are large and quick to make again, so they only live as long as the app does.
        scope.launch(Dispatchers.IO) { lock.withLock { if (loads.isEmpty()) decoded.deleteRecursively() } }
    }

    /** @param urls where each file may be, best place first */
    suspend fun load(
        sound: CardSound,
        urls: (String) -> List<String>,
    ): Result<LoadedSound> {
        val key = sound.files.joinToString("+")
        val load =
            lock.withLock {
                loads[key]?.takeUnless { it.isCompleted && it.getCompletionExceptionOrNull() != null }
                    ?: scope.async(Dispatchers.IO) { make(key, sound, urls) }.also { loads[key] = it }
            }
        return runCatching { load.await() }
    }

    private suspend fun make(
        key: String,
        sound: CardSound,
        urls: (String) -> List<String>,
    ): LoadedSound {
        val files = sound.files.map { file -> downloads.withPermit { original(file, urls(file)) } }
        val pcm = PcmMixer.mix(files.map(PcmDecoder::decode))
        decoded.mkdirs()
        val wav = File(decoded, sha1(key) + ".wav")
        WavWriter.write(pcm, wav)
        return LoadedSound(wav, Waveform.peaks(pcm, WAVE_BARS), pcm.durationMs)
    }

    private fun original(
        name: String,
        urls: List<String>,
    ): File {
        val file = File(originals, sha1(name))
        if (file.length() > 0) return file
        originals.mkdirs()
        var problem = IOException("Nowhere to load $name from")
        for (url in urls) {
            try {
                client.newCall(Request.Builder().url(url).build()).execute().use { response ->
                    if (!response.isSuccessful) throw IOException("$url answered ${response.code}")
                    val part = File.createTempFile("part", null, originals)
                    try {
                        part.outputStream().use { response.body.byteStream().copyTo(it) }
                        if (!part.renameTo(file)) throw IOException("Couldn't keep $name")
                    } finally {
                        part.delete()
                    }
                }
                return file
            } catch (e: IOException) {
                problem = e
            }
        }
        throw problem
    }

    private fun sha1(text: String): String =
        MessageDigest.getInstance("SHA-1").digest(text.toByteArray()).joinToString("") { "%02x".format(it) }

    companion object {
        const val WAVE_BARS = 48
        private const val MAX_DOWNLOADS = 3
    }
}
