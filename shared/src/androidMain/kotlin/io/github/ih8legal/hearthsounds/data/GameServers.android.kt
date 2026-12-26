package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.net.HttpURLConnection.HTTP_PARTIAL
import java.util.concurrent.TimeUnit

private val gameClient by lazy {
    OkHttpClient.Builder().connectTimeout(5, TimeUnit.SECONDS).build()
}

/** Keeps the injectable client used by Android's integration tests and the app's shared User-Agent. */
fun GameServers(client: OkHttpClient): GameServers =
    GameServers { server, path, range -> downloadRange(client, server, path, range) }

actual suspend fun downloadRange(server: String, path: String, range: LongRange): ByteArray =
    downloadRange(gameClient, server, path, range)

private suspend fun downloadRange(client: OkHttpClient, server: String, path: String, range: LongRange): ByteArray =
    withContext(ioDispatcher) {
        val part = "${range.first}-${range.last}"
        val url = server + path
        val request = Request.Builder().url(url).header("Range", "bytes=$part").build()
        client.newCall(request).execute().use { response ->
            if (response.code in NOT_FOUND) throw NotOnServer("$url answered ${response.code}")
            val sent = response.header("Content-Range").orEmpty()
            if (response.code != HTTP_PARTIAL || "bytes $part/" !in sent) {
                throw IOException("$url answered ${response.code} $sent")
            }
            response.body.bytes()
        }
    }

actual fun monotonicMillis(): Long = android.os.SystemClock.elapsedRealtime()

private val NOT_FOUND = setOf(403, 404, 410)
