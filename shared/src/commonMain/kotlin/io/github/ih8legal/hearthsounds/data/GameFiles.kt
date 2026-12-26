package io.github.ih8legal.hearthsounds.data

import kotlinx.serialization.Serializable
import kotlin.io.encoding.Base64
import kotlin.io.encoding.ExperimentalEncodingApi

/**
 * Where Blizzard's servers keep each sound inside the game's files, so the app can fetch one sound without the
 * megabytes around it. Made by tools/game_sounds.py. tools/sound_places.py explains the numbers.
 */
@Serializable
class GameFiles(
    val version: String,
    val servers: List<String>,
    private val files: List<GameFile>,
    /** The Vorbis headers that the game leaves out of its sounds, in Base64, by checksum. */
    private val headers: Map<Long, String>,
    /** A line for each sound: its name, a tab, which file it is in, and its place there. */
    private val sounds: String,
) {
    /** Sorting out over 31,000 lines takes a moment, so it waits until the first card is opened. */
    private val places by lazy { sounds.lineSequence().associate { it.substringBefore('\t') to it.substringAfter('\t') } }

    /** Where a sound is, or null if it isn't in the game. A line that makes no sense counts as that too. */
    fun place(sound: String): GamePlace? {
        val numbers = places[sound]?.split(' ')?.map { it.toIntOrNull()?.takeIf { n -> n >= 0 } ?: return null }
        val file = numbers?.first()?.let(files::getOrNull) ?: return null
        return if (numbers.size < 3) null else GamePlace(file, numbers.drop(1))
    }

    @OptIn(ExperimentalEncodingApi::class)
    fun header(checksum: Long): ByteArray? = headers[checksum]?.let(Base64.Default::decode)
}

/** One of the game's files, or an archive with several. The pieces that hold the contents begin at [start]. */
@Serializable
data class GameFile(
    val key: String,
    val start: Long,
)

/**
 * The bytes of one sound or texture inside one of the game's files.
 *
 * @param numbers where it starts and how many bytes are stored. If those are packed blocks: how many bytes to skip in
 * them, its real size, and each block's packed and real size.
 */
data class GamePlace(
    private val file: GameFile,
    private val numbers: List<Int>,
) {
    private val start get() = numbers[0]
    private val stored get() = numbers[1]

    /** The file's address on a server. */
    val path: String get() = with(file.key) { "${take(2)}/${substring(2, 4)}/$this" }

    /** The part of the file to ask for. */
    val range: LongRange get() = position(start)..position(start + stored - 1)

    /** Every 64 KB piece of a file has a one-byte mark before it. */
    private fun position(at: Int): Long = file.start + at + at / PIECE + 1

    /**
     * The contents, from the bytes in [range].
     *
     * @throws IOException if they don't fit the numbers
     */
    fun unpack(download: ByteArray): ByteArray =
        try {
            val bytes = withoutMarks(download)
            if (numbers.size == PLAIN) bytes else unpackBlocks(bytes)
        } catch (e: RuntimeException) {
            throw IOException("It isn't where the list says", e)
        }

    private fun withoutMarks(download: ByteArray): ByteArray {
        val bytes = ByteArray(stored)
        var from = 0
        var to = 0
        while (to < stored) {
            val size = minOf(PIECE - (start + to) % PIECE, stored - to)
            if (from + size > download.size) throw IOException("The download is too short")
            download.copyInto(bytes, to, from, from + size)
            to += size
            from += size + 1
        }
        return bytes
    }

    private fun unpackBlocks(bytes: ByteArray): ByteArray {
        val skip = numbers[2]
        val blocks = numbers.drop(4).chunked(2)
        val contents = ByteArray(blocks.sumOf { it[1] })
        var from = 0
        var to = 0
        for ((packed, size) in blocks) {
            if (packed == size) {
                bytes.copyInto(contents, to, from, from + size)
            } else {
                Lz4.unpack(bytes, from, from + packed, contents, to, to + size)
            }
            from += packed
            to += size
        }
        return contents.copyOfRange(skip, skip + numbers[3])
    }

    private companion object {
        const val PIECE = 65536

        /** How many numbers a place has when nothing is packed. */
        const val PLAIN = 2
    }
}
