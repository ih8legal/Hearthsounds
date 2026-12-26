package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection.HTTP_OK
import java.util.zip.GZIPInputStream

/**
 * A list that says how to draw things.
 *
 * @property isRight whether it is the one that was asked for. If that can't be had, an older one is better than nothing.
 */
class DrawingList<T>(
    val content: T,
    val isRight: Boolean,
)

/**
 * Lists that say how to draw things. The app comes with them, but newer ones may have been published since.
 *
 * @param bundled opens one of the app's own files
 * @param folder where newer lists are kept
 * @param make makes a list from its text, or throws an [IllegalArgumentException] if that makes no sense
 */
class DrawingLists<T>(
    private val bundled: (String) -> InputStream,
    private val folder: File,
    private val client: OkHttpClient,
    private val make: (String) -> T,
) {
    private val lock = Mutex()

    /** The list that was used last, with its mark. */
    private var last: Pair<String, DrawingList<T>>? = null

    /**
     * A list from the phone, or else the newest one that was published.
     *
     * @param mark the start of the list's SHA-1. The card list has it, so an old one isn't taken for the right one.
     */
    suspend fun get(
        name: String,
        mark: String,
        schema: Int,
    ): DrawingList<T> =
        lock.withLock {
            last?.takeIf { it.first == mark }?.second ?: withContext(Dispatchers.IO) { find(name, mark, schema) }
        }

    private fun find(
        name: String,
        mark: String,
        schema: Int,
    ): DrawingList<T> {
        val saved = File(folder, "$name.json")
        val onPhone = listOf(saved::inputStream) + { bundled("art/$name.json") }
        val found = onPhone.mapNotNull { open -> runCatching { open().use { it.readBytes() } }.getOrNull() }
        val right = found.find { mark.isNotEmpty() && sha1(it).startsWith(mark) }
        return try {
            val bytes = right ?: client.unpacked("$PUBLISHED/art-$schema/$name.json.gz")
            DrawingList(read(bytes), isRight = true).also { list ->
                last = mark to list
                if (right == null) saved.keep(bytes)
            }
        } catch (e: IOException) {
            // Most files stay where they are when the game changes, so an older list is worth a try.
            DrawingList(read(found.firstOrNull() ?: throw e), isRight = false)
        }
    }

    private fun read(bytes: ByteArray): T =
        try {
            make(bytes.decodeToString())
        } catch (e: IllegalArgumentException) {
            throw IOException("The list can't be read", e)
        }
}

/** What is in a file that was published with gzip. */
internal fun OkHttpClient.unpacked(url: String): ByteArray =
    newCall(Request.Builder().url(url).build()).execute().use { response ->
        if (response.code != HTTP_OK) throw IOException("$url answered ${response.code}")
        GZIPInputStream(response.body.byteStream()).use { it.readBytes() }
    }
