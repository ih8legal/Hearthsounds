@file:OptIn(kotlin.js.ExperimentalWasmJsInterop::class)

package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.CancellationException

private val gameCache = BrowserCache("hearthsounds-game")

actual suspend fun downloadRange(server: String, path: String, range: LongRange): ByteArray {
    val key = "$path/${range.first}-${range.last}"
    try {
        gameCache.get(key)?.let { return it }
    } catch (e: CancellationException) {
        throw e
    } catch (_: Throwable) {
    }
    val response = browserFetch("/game/$path/${range.first}-${range.last}")
    if (response.status == 404) throw NotOnServer("The relay has no file at $path")
    if (response.status != 206) throw IOException("The relay answered ${response.status} for $path")
    try {
        gameCache.put(key, response.bytes)
    } catch (e: CancellationException) {
        throw e
    } catch (_: Throwable) {
    }
    return response.bytes
}

@JsFun("() => Math.floor(performance.now())")
private external fun browserMonotonicMillis(): Double

actual fun monotonicMillis(): Long = browserMonotonicMillis().toLong()
