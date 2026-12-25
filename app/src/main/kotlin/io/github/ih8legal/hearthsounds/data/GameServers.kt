package io.github.ih8legal.hearthsounds.data

import android.os.SystemClock
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.net.HttpURLConnection.HTTP_PARTIAL
import java.util.concurrent.ConcurrentHashMap

/** Fetches parts of the game's files. Blizzard has several servers with the same files. */
class GameServers(
    private val client: OkHttpClient,
) {
    private val downloads = Semaphore(MAX_DOWNLOADS)

    /** When a server last failed to answer. */
    private val silentSince = ConcurrentHashMap<String, Long>()

    /**
     * What [read] makes of the bytes at a place, from the first server that has them in good order.
     *
     * @param read throws an [IOException] if the bytes are damaged
     */
    suspend fun <T> fetch(
        servers: List<String>,
        place: GamePlace,
        read: (ByteArray) -> T,
    ): T {
        var problem: IOException = NotOnServer("No server to load ${place.path} from")
        val left = servers.toMutableList()
        while (left.isNotEmpty()) {
            try {
                val bytes =
                    downloads.withPermit {
                        // Choose only now: while this waited, another download may have found that a server doesn't answer.
                        val server = left.minBy(::isSilent)
                        left -= server
                        download(server, place)
                    }
                return read(bytes)
            } catch (e: IOException) {
                // "Couldn't reach the server" says more than "not there", so it wins.
                if (problem is NotOnServer) problem = e
            }
        }
        throw problem
    }

    /** Servers that didn't answer lately are tried last, so a network that blocks one doesn't slow everything down. */
    private fun isSilent(server: String): Boolean =
        silentSince[server]?.let { SystemClock.elapsedRealtime() - it < SILENT_MS } ?: false

    private fun download(
        server: String,
        place: GamePlace,
    ): ByteArray {
        val url = server + place.path
        val range = place.range
        val part = "${range.first}-${range.last}"
        val request = Request.Builder().url(url).header("Range", "bytes=$part").build()
        try {
            val bytes =
                client.newCall(request).execute().use { response ->
                    if (response.code in NOT_FOUND) throw NotOnServer("$url answered ${response.code}")
                    // A server that ignores the range would send everything around it too, which can be over 50 MB.
                    val sent = response.header("Content-Range").orEmpty()
                    if (response.code != HTTP_PARTIAL || "bytes $part/" !in sent) throw IOException("$url answered ${response.code} $sent")
                    place.unpack(response.body.source().readByteArray(range.last - range.first + 1))
                }
            silentSince.remove(server)
            return bytes
        } catch (e: IOException) {
            if (e !is NotOnServer) silentSince[server] = SystemClock.elapsedRealtime()
            throw e
        }
    }

    private companion object {
        const val MAX_DOWNLOADS = 4
        const val SILENT_MS = 5 * 60_000L

        /** Some servers say 403 for a file they don't have. */
        val NOT_FOUND = setOf(403, 404, 410)
    }
}

class NotOnServer(
    message: String,
) : IOException(message)
