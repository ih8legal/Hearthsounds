package io.github.ih8legal.hearthsounds.data

import kotlinx.serialization.Serializable
import java.io.IOException
import java.util.Base64

/**
 * Where Blizzard's server keeps each sound inside the game's files, so the app can fetch one sound without the
 * megabytes around it. Made by tools/game_sounds.py. tools/sound_places.py explains the numbers.
 */
@Serializable
class GameFiles(
    val version: String,
    val servers: List<String>,
    private val files: List<GameFile>,
    /** The Vorbis headers that the game leaves out of its sounds, in Base64, by checksum. */
    private val headers: Map<Long, String>,
    private val sounds: Map<String, IntArray>,
) {
    fun place(sound: String): GamePlace? = sounds[sound]?.let { GamePlace(files[it[0]], it) }

    fun header(checksum: Long): ByteArray? = headers[checksum]?.let(Base64.getDecoder()::decode)
}

/** One of the game's files, or an archive with several. The pieces that hold the contents begin at [start]. */
@Serializable
class GameFile(
    val key: String,
    val start: Long,
)

/**
 * The bytes of one sound inside one of the game's files.
 *
 * @param numbers the file, then where the sound starts and how many bytes are stored. If those are packed blocks: how
 * many bytes to skip in them, the sound's size, and each block's packed and real size.
 */
class GamePlace(
    private val file: GameFile,
    private val numbers: IntArray,
) {
    private val start get() = numbers[1]
    private val stored get() = numbers[2]

    /** The file's address on a server. */
    val path: String get() = with(file.key) { "${take(2)}/${substring(2, 4)}/$this" }

    /** The part of the file to ask for. */
    val range: LongRange get() = position(start)..position(start + stored - 1)

    /** Every 64 KB piece of a file has a one-byte mark before it. */
    private fun position(at: Int): Long = file.start + at + at / PIECE + 1

    /** The sound, from the bytes in [range]. */
    fun unpack(download: ByteArray): ByteArray {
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
        return if (numbers.size == PLAIN) bytes else unpackBlocks(bytes)
    }

    private fun unpackBlocks(bytes: ByteArray): ByteArray {
        val skip = numbers[3]
        val blocks = numbers.drop(5).chunked(2)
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
        return contents.copyOfRange(skip, skip + numbers[4])
    }

    private companion object {
        const val PIECE = 65536

        /** How many numbers a place has when nothing is packed. */
        const val PLAIN = 3
    }
}
