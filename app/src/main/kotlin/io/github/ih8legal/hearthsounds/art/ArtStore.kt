package io.github.ih8legal.hearthsounds.art

import android.graphics.Bitmap
import android.graphics.Color
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.GameServers
import io.github.ih8legal.hearthsounds.data.PUBLISHED
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection.HTTP_OK
import java.nio.ByteBuffer
import java.security.MessageDigest
import java.util.zip.GZIPInputStream

/** The versions of a card's art. The names are the ones in the card list. */
enum class ArtVersion(
    val code: String,
) {
    NORMAL(""),
    GOLDEN("golden"),
    SIGNATURE("signature"),
    ;

    companion object {
        fun of(card: Card): List<ArtVersion> = entries.filter { it == NORMAL || it.code in card.versions }
    }
}

/** Everything it takes to draw a golden or signature version of a card's art. */
class LoadedLook(
    val look: Look,
    val textures: Map<Int, LoadedTexture>,
    /** The picture inside the bars around it, in pixels of the look's main texture and from the top. */
    val inside: ArtTrim.Bounds,
) {
    private var shownAt = 0L

    /** How long this has been moving. The full screen goes on where the card's page was. */
    fun seconds(now: Long): Double {
        if (shownAt == 0L) shownAt = now
        return (now - shownAt) / 1e9
    }
}

/** The lowest row of its [pixels] comes first. */
class LoadedTexture(
    val pixels: Bitmap,
    val source: TextureSource,
)

/**
 * Loads golden and signature art: the list that says how to draw a set's cards, and then the textures out of the game's
 * files. The textures stay on the phone until newer ones need the room.
 *
 * @param bundled opens one of the app's own files. It has a list for every set, but newer ones may have been published.
 */
class ArtStore(
    private val bundled: (String) -> InputStream,
    cacheDir: File,
    private val client: OkHttpClient,
    private val servers: GameServers,
    private val scope: CoroutineScope,
) {
    private val lists = File(cacheDir, "art")
    private val textures = File(cacheDir, "textures")

    private val listLock = Mutex()

    /** The list that was used last, with the mark of the one that was asked for. */
    private var lastList: Pair<String, ArtList>? = null

    private val lock = Mutex()

    /** Least recently used first. */
    private val loads = LinkedHashMap<String, Deferred<LoadedLook>>(16, 0.75f, true)

    /** @param index the card list, which has a mark for each set's list, so an old one isn't taken for the right one */
    suspend fun load(
        card: Card,
        version: ArtVersion,
        index: CardIndex,
    ): Result<LoadedLook> {
        val mark = index.set(card.set)?.art.orEmpty()
        val key = "${card.id} ${version.code} $mark"
        val load =
            lock.withLock {
                loads[key]?.takeIf(::isUsable)
                    ?: scope.async(Dispatchers.IO) { make(card, version, listFor(card.set, mark, index.schema)) }.also {
                        loads[key] = it
                        // Their pictures take a few megabytes of memory each.
                        while (loads.size > MOST_LOADED) loads.remove(loads.keys.first())
                    }
            }
        val result = runCatching { load.await() }
        currentCoroutineContext().ensureActive()
        return result
    }

    @OptIn(ExperimentalCoroutinesApi::class)
    private fun isUsable(load: Deferred<LoadedLook>): Boolean = !load.isCompleted || load.getCompletionExceptionOrNull() == null

    private suspend fun make(
        card: Card,
        version: ArtVersion,
        list: ArtList,
    ): LoadedLook {
        val look = list.look(card.id, version.code) ?: throw IOException("The list doesn't say how to draw ${card.id} ${version.code}")
        val loaded =
            coroutineScope {
                look.textures.map { async { it to texture(list.texture(it), list.servers) } }.awaitAll().toMap()
            }
        makeRoom()
        val main = loaded.getValue(look.main).pixels
        // What moves at the edge of the picture can bend the bar into it, so stay further away from that.
        val inside =
            ArtTrim.bounds(main.width, main.height, inside = 3) { x, y ->
                main.getPixel(x, main.height - 1 - y) or Color.BLACK // Its alpha means something else.
            }
        return LoadedLook(look, loaded, inside)
    }

    private suspend fun listFor(
        set: String,
        mark: String,
        schema: Int,
    ): ArtList =
        listLock.withLock {
            lastList?.takeIf { it.first == mark }?.second ?: findList(set, mark, schema)
        }

    /** The list with this [mark] from the phone, or else the newest one that was published. */
    private fun findList(
        set: String,
        mark: String,
        schema: Int,
    ): ArtList {
        val saved = File(lists, "$set.json")
        val onPhone = listOf(saved::inputStream) + { bundled("art/$set.json") }
        val found = onPhone.mapNotNull { open -> runCatching { open().use { it.readBytes() } }.getOrNull() }
        val right = found.find { mark.isNotEmpty() && sha1(it).startsWith(mark) }
        return try {
            val bytes = right ?: download("$PUBLISHED/art-$schema/$set.json.gz")
            read(bytes).also { list ->
                lastList = mark to list
                if (right == null) keep(bytes, saved)
            }
        } catch (e: IOException) {
            // Most files stay where they are when the game changes, so an older list is worth a try. The next card asks
            // for the right one again.
            read(found.firstOrNull() ?: throw e)
        }
    }

    private fun download(url: String): ByteArray =
        client.newCall(Request.Builder().url(url).build()).execute().use { response ->
            if (response.code != HTTP_OK) throw IOException("$url answered ${response.code}")
            GZIPInputStream(response.body.byteStream()).use { it.readBytes() }
        }

    private fun read(list: ByteArray): ArtList =
        try {
            json.decodeFromString(list.decodeToString())
        } catch (e: SerializationException) {
            throw IOException("The list can't be read", e)
        }

    /** A texture from the phone, or else from the first server that has it in good order. */
    private suspend fun texture(
        source: TextureSource,
        from: List<String>,
    ): LoadedTexture {
        val file = File(textures, sha1(source.place.toString().toByteArray()))
        if (file.length() > 0) {
            try {
                return LoadedTexture(pixels(file.readBytes(), source), source).also { file.setLastModified(System.currentTimeMillis()) }
            } catch (_: IOException) {
                file.delete() // It can't be read, so get it again.
            }
        }
        return servers.fetch(from, source.place) { bytes ->
            LoadedTexture(pixels(bytes, source), source).also { keep(bytes, file) }
        }
    }

    private fun pixels(
        bytes: ByteArray,
        source: TextureSource,
    ): Bitmap {
        val decoded = TextureFormat.decode(bytes, source.width, source.height, source.format)
        val bitmap = Bitmap.createBitmap(source.width, source.height, Bitmap.Config.ARGB_8888)
        bitmap.isPremultiplied = false // The alpha is a number like the others, and mustn't change them.
        bitmap.copyPixelsFromBuffer(ByteBuffer.wrap(decoded))
        return bitmap
    }

    /** If the phone can't keep a file, it is only downloaded again next time. */
    private fun keep(
        bytes: ByteArray,
        file: File,
    ) {
        val folder = checkNotNull(file.parentFile)
        folder.mkdirs()
        try {
            val new = File.createTempFile("new", null, folder)
            try {
                new.writeBytes(bytes)
                new.renameTo(file)
            } finally {
                new.delete()
            }
        } catch (_: IOException) {
            // The phone is full.
        }
    }

    /** Deletes the textures that weren't used for the longest time, if all of them take too much room. */
    private fun makeRoom() {
        // The times are read only once, because another load can change them.
        val files = textures.listFiles().orEmpty().map { it to it.lastModified() }.sortedByDescending { it.second }
        var size = 0L
        for ((file) in files) {
            size += file.length()
            if (size > MOST_KEPT) file.delete()
        }
    }

    private fun sha1(bytes: ByteArray): String = MessageDigest.getInstance("SHA-1").digest(bytes).joinToString("") { "%02x".format(it) }

    private companion object {
        val json = Json { ignoreUnknownKeys = true }
        const val MOST_LOADED = 6
        const val MOST_KEPT = 150_000_000L
    }
}
