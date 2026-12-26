package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.CoroutineDispatcher

/**
 * Thrown when reading, unpacking, or fetching data fails. Maps to `java.io.IOException` on Android.
 */
expect open class IOException : Exception {
    constructor(message: String?)

    constructor(message: String?, cause: Throwable?)
}

/** Removes diacritical marks from [text] using Unicode NFD decomposition. */
expect fun normalizeNfd(text: String): String

/** Dispatcher for blocking I/O work (`Dispatchers.IO` on Android, `Dispatchers.Default` in the browser). */
expect val ioDispatcher: CoroutineDispatcher

/** Encodes a little-endian 16-bit integer into this array at [at]. */
fun ByteArray.putShortLE(
    at: Int,
    value: Short,
) {
    val v = value.toInt()
    this[at] = (v and 0xFF).toByte()
    this[at + 1] = ((v ushr 8) and 0xFF).toByte()
}

/** Encodes a little-endian 32-bit integer into this array at [at]. */
fun ByteArray.putIntLE(
    at: Int,
    value: Int,
) {
    this[at] = (value and 0xFF).toByte()
    this[at + 1] = ((value ushr 8) and 0xFF).toByte()
    this[at + 2] = ((value ushr 16) and 0xFF).toByte()
    this[at + 3] = ((value ushr 24) and 0xFF).toByte()
}

/** Reads an unsigned little-endian 16-bit integer from this array at [at]. */
fun ByteArray.getUShortLE(at: Int): Int = (this[at].toInt() and 0xFF) or ((this[at + 1].toInt() and 0xFF) shl 8)

/** Reads a little-endian 32-bit integer from this array at [at]. */
fun ByteArray.getIntLE(at: Int): Int =
    (this[at].toInt() and 0xFF) or
        ((this[at + 1].toInt() and 0xFF) shl 8) or
        ((this[at + 2].toInt() and 0xFF) shl 16) or
        ((this[at + 3].toInt() and 0xFF) shl 24)

/** Reads a little-endian 64-bit integer from this array at [at]. */
fun ByteArray.getLongLE(at: Int): Long =
    (this[at].toLong() and 0xFFL) or
        ((this[at + 1].toLong() and 0xFFL) shl 8) or
        ((this[at + 2].toLong() and 0xFFL) shl 16) or
        ((this[at + 3].toLong() and 0xFFL) shl 24) or
        ((this[at + 4].toLong() and 0xFFL) shl 32) or
        ((this[at + 5].toLong() and 0xFFL) shl 40) or
        ((this[at + 6].toLong() and 0xFFL) shl 48) or
        ((this[at + 7].toLong() and 0xFFL) shl 56)
