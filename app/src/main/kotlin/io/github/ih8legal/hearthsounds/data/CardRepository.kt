package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.decodeFromStream
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import java.io.File
import java.io.InputStream
import java.net.HttpURLConnection.HTTP_OK
import java.util.zip.GZIPInputStream

private val json = Json { ignoreUnknownKeys = true }

/** Where this repo's "Card list" job puts what it makes. */
const val PUBLISHED = "https://raw.githubusercontent.com/ih8legal/Hearthsounds/card-list"

/**
 * Gets the card list: the one inside the app, or a newer one published since. This repo's "Card list" job publishes one
 * when the game or its cards change, so new cards and moved sounds don't need a new version of the app.
 *
 * @param bundled opens the list inside the app
 * @param folder where a newer list is kept
 */
class CardRepository(
    private val bundled: () -> InputStream,
    private val folder: File,
    private val client: OkHttpClient,
) {
    private val saved = File(folder, "index.json")

    /** The server's mark for the last list it sent, so the app doesn't download the same one twice. */
    private val seen = File(folder, "seen")

    /** The newest list on the phone. */
    suspend fun load(): Result<CardIndex> = withContext(Dispatchers.IO) { runCatching { savedIfNewer() ?: read(bundled()) } }

    /**
     * A list newer than [current], if one was published. If anything goes wrong there is none: the app goes on with the
     * list it has, and asks again the next time it opens.
     */
    suspend fun refresh(current: CardIndex): CardIndex? =
        withContext(Dispatchers.IO) {
            runCatching {
                // There is a list for each layout, so apps that can only read an older one don't get the newest.
                val request = Request.Builder().url("$PUBLISHED/index-${current.schema}.json.gz")
                if (seen.exists()) request.header("If-None-Match", seen.readText())
                client.newCall(request.build()).execute().use { if (it.code == HTTP_OK) keep(it, current) else null }
            }.getOrNull()
        }

    private fun keep(
        response: Response,
        current: CardIndex,
    ): CardIndex? {
        folder.mkdirs()
        val new = File.createTempFile("new", null, folder)
        try {
            GZIPInputStream(response.body.byteStream()).use { list -> new.outputStream().use { list.copyTo(it) } }
            val index = read(new.inputStream())
            val better = index.schema == current.schema && index.built > current.built && index.cards.isNotEmpty()
            if (better && !new.renameTo(saved)) return null
            response.header("ETag")?.let(seen::writeText)
            return index.takeIf { better }
        } finally {
            new.delete()
        }
    }

    /** After an update of the app, the list inside it can be the newer one, or have another layout. */
    private fun savedIfNewer(): CardIndex? {
        if (!saved.exists()) return null
        return try {
            val (schema, built) = about(saved.inputStream())
            val (ourSchema, ourBuilt) = about(bundled())
            if (schema == ourSchema && built > ourBuilt) read(saved.inputStream()) else null
        } catch (_: Exception) {
            folder.deleteRecursively() // It can't be read, so get it again.
            null
        }
    }

    @OptIn(ExperimentalSerializationApi::class)
    private fun read(list: InputStream): CardIndex = list.use { json.decodeFromStream(CardIndex.serializer(), it) }

    /** A list's layout and when it was made. Both are at its start, and reading all of it takes a while. */
    private fun about(list: InputStream): MatchResult.Destructured {
        val start = list.buffered().use { it.iterator().asSequence().take(START).toList() }
        return checkNotNull(ABOUT.find(start.toByteArray().decodeToString())).destructured
    }

    private companion object {
        const val START = 200
        val ABOUT = Regex("^\\{\"schema\":(\\d+),\"built\":\"([^\"]+)\"")
    }
}
