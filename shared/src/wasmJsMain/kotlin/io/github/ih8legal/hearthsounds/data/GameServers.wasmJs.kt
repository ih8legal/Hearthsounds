@file:OptIn(kotlin.js.ExperimentalWasmJsInterop::class)

package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.await
import kotlin.js.JsAny
import kotlin.js.Promise

private external interface FetchBytes : JsAny {
    val length: Int
    operator fun get(index: Int): Int
}

private external interface FetchResult : JsAny {
    val status: Int
    val bytes: FetchBytes
}

/** The relay encodes the requested range in its URL and forwards it to Blizzard. */
@JsFun(
    """async (path, first, last) => {
        const response = await fetch('/game/' + path + '/' + first + '-' + last);
        return {
            status: response.status,
            bytes: new Uint8Array(response.ok ? await response.arrayBuffer() : 0)
        };
    }"""
)
private external fun browserFetchRange(path: String, first: Double, last: Double): Promise<FetchResult>

actual suspend fun downloadRange(server: String, path: String, range: LongRange): ByteArray {
    val response =
        try {
            browserFetchRange(path, range.first.toDouble(), range.last.toDouble()).await()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Throwable) {
            throw IOException("The relay couldn't fetch $path", e)
        }
    if (response.status == 404) throw NotOnServer("The relay has no file at $path")
    if (response.status != 206) throw IOException("The relay answered ${response.status} for $path")
    return ByteArray(response.bytes.length) { response.bytes[it].toByte() }
}

@JsFun("() => Math.floor(performance.now())")
private external fun browserMonotonicMillis(): Double

actual fun monotonicMillis(): Long = browserMonotonicMillis().toLong()
