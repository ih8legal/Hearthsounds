package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit

/**
 * Fetches parts of the game's files. Android asks Blizzard directly; the browser asks our same-origin relay.
 * The transport is platform-specific, while retrying servers and unpacking game files are shared.
 */
class GameServers(\n    private val fetchRange: suspend (server: String, path: String, range: LongRange) -> ByteArray = ::downloadRange,\n) {
    private val downloads = Semaphore(MAX_DOWNLOADS)
    private val silentSince = mutableMapOf<String, Long>()
    private val silenceLock = Mutex()

    /**
     * What [read] makes of the bytes at a place, from the first server that has them in good order.
     *
     * @param read throws [IOException] if the bytes are damaged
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
                val bytes = downloads.withPermit {
                    // Choose only now: while this waited, another download may have found a server that doesn't answer.
                    val server = left.minBy { isSilent(it) }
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

    /** Servers that didn't answer lately are tried last. */
    private suspend fun isSilent(server: String): Boolean =
        silenceLock.withLock {
            silentSince[server]?.let { monotonicMillis() - it < SILENT_MS } ?: false
        }

    private suspend fun download(server: String, place: GamePlace): ByteArray {
        try {
            val bytes = fetchRange(server, place.path, place.range)
            val unpacked = place.unpack(bytes)
            silenceLock.withLock { silentSince.remove(server) }
            return unpacked
        } catch (e: IOException) {
            if (e !is NotOnServer) silenceLock.withLock { silentSince[server] = monotonicMillis() }
            throw e
        }
    }

    private companion object {
        const val MAX_DOWNLOADS = 4
        const val SILENT_MS = 5 * 60_000L
    }
}

/** Fetches one byte range. On the web, [server] is intentionally ignored in favor of the local relay. */
expect suspend fun downloadRange(server: String, path: String, range: LongRange): ByteArray

/** A monotonic clock for temporarily avoiding servers that recently failed. */
expect fun monotonicMillis(): Long

class NotOnServer(message: String) : IOException(message)
