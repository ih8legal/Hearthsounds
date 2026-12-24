package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.data.GameFile
import io.github.ih8legal.hearthsounds.data.GameFiles
import io.github.ih8legal.hearthsounds.data.GamePlace
import io.github.ih8legal.hearthsounds.data.Lz4
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.io.IOException

class GamePlaceTest {
    private val piece = 65536
    private val contents = ByteArray(200_000) { (it * 7 % 251 xor (it shr 8 and 255)).toByte() }

    /** The contents the way Blizzard's server stores them, [start] bytes into a file: a mark before every 64 KB. */
    private fun stored(
        contents: ByteArray,
        start: Int,
    ): ByteArray =
        contents.toList().chunked(piece).fold(ByteArray(start) { 'x'.code.toByte() }) { all, part ->
            all + 'N'.code.toByte() + part.toByteArray()
        }

    private fun fetch(
        file: ByteArray,
        start: Int,
        vararg numbers: Int,
    ): ByteArray {
        val place = GamePlace(GameFile("aabbcc", start.toLong()), numbers.toList())
        return place.unpack(file.copyOfRange(place.range.first.toInt(), place.range.last.toInt() + 1))
    }

    @Test
    fun `it asks for the sound and the marks inside it, and nothing else`() {
        val file = GameFile("aabbcc", 1000)
        assertEquals("aa/bb/aabbcc", GamePlace(file, listOf(0, 100)).path)
        assertEquals(1001L..1100L, GamePlace(file, listOf(0, 100)).range)
        assertEquals(1000L + piece - 9..1000L + piece + 11, GamePlace(file, listOf(piece - 10, 20)).range)
        assertEquals(1000L + piece + 2..1000L + piece + 21, GamePlace(file, listOf(piece, 20)).range)
        val far = GamePlace(GameFile("aabbcc", 268_000_000), listOf(58_000_000, 100)).range
        assertEquals(268_000_000L + 58_000_000 + 885 + 1, far.first)
    }

    @Test
    fun `a sound anywhere in a file comes out whole`() {
        val file = stored(contents, 36)
        for ((at, size) in listOf(0 to 1, 0 to piece, piece - 1 to 2, piece to 1, piece to piece, 10 to 180_000, 199_999 to 1)) {
            assertArrayEquals("$at $size", contents.copyOfRange(at, at + size), fetch(file, 36, at, size))
        }
    }

    @Test
    fun `a sound in packed blocks comes out whole`() {
        // Two blocks: one packed, one plain. The sound starts in the first and ends in the second.
        val file = stored(ByteArray(piece - 100) + packed + contents.copyOf(1000), 5)
        val sound = fetch(file, 5, piece - 100, packed.size + 1000, 1300, 500, packed.size, unpacked.size, 1000, 1000)
        assertArrayEquals(unpacked.copyOfRange(1300, unpacked.size) + contents.copyOf(500 - (unpacked.size - 1300)), sound)
    }

    @Test
    fun `a download that was cut off is refused`() {
        val place = GamePlace(GameFile("aabbcc", 0), listOf(0, 100))
        assertThrows(IOException::class.java) { place.unpack(ByteArray(99)) }
    }

    @Test
    fun `numbers that make no sense are refused instead of crashing the app`() {
        val file = GameFile("aabbcc", 0)
        for (numbers in listOf("0 9 5 9 9 9", "0 9 0 9 9", "0 9 0 9", "0 9 0 2000000000 9 9", "0 9 0 9 20 9", "0 9 0 9 4 4")) {
            assertThrows(numbers, IOException::class.java) { GamePlace(file, numbers.split(' ').map(String::toInt)).unpack(ByteArray(9)) }
        }
        val lines = listOf("No numbers\t", "Words\t0 one 2", "Short\t0 1", "No such file\t7 1 2", "Negative\t0 -1 2", "No tab", "Good\t0 1 2")
        val game = GameFiles("1", emptyList(), listOf(file), emptyMap(), lines.joinToString("\n"))
        assertEquals(listOf("Good"), lines.map { it.substringBefore('\t') }.filter { game.place(it) != null })
    }

    @Test
    fun `packed blocks are unpacked`() {
        val out = ByteArray(unpacked.size + 2)
        Lz4.unpack(byteArrayOf(9) + packed + 9, 1, packed.size + 1, out, 1, out.size - 1)
        assertArrayEquals(byteArrayOf(0) + unpacked + 0, out)
    }

    @Test
    fun `damaged blocks are refused instead of crashing the app`() {
        for (size in listOf(unpacked.size - 1, unpacked.size + 1)) {
            assertThrows(IOException::class.java) { Lz4.unpack(packed, 0, packed.size, ByteArray(size), 0, size) }
        }
        for (cut in 0 until packed.size) {
            assertThrows(IOException::class.java) { Lz4.unpack(packed, 0, cut, ByteArray(unpacked.size), 0, unpacked.size) }
        }
        val random = java.util.Random(1)
        repeat(2000) {
            val bad = packed.copyOf().also { it[random.nextInt(it.size)] = random.nextInt().toByte() }
            try {
                Lz4.unpack(bad, 0, bad.size, ByteArray(unpacked.size), 0, unpacked.size)
            } catch (_: IOException) {
            }
        }
    }

    private companion object {
        /** Has long plain parts, long repeats, and repeats that overlap themselves. */
        val unpacked =
            ByteArray(300) { (it * 37 % 251).toByte() } + "ab".repeat(200).toByteArray() + ByteArray(600) +
                "The end, the end.".toByteArray()

        /** The same, packed by the reference LZ4 library. */
        @OptIn(ExperimentalStdlibApi::class)
        val packed =
            (
                "ffec00254a6f94b9de082d52779cc1e610355a7fa4c9ee183d6287acd1f620456a8fb4d903284d7297bce10b30557a9fc4e913385d82a7cc" +
                    "f11b40658aafd4f923486d92b7dc062b50759abfe40e33587da2c7ec163b6085aacff41e43688db2d701264b7095badf092e5378" +
                    "9dc2e711365b80a5caef193e6388add2f721466b90b5da04294e7398bde20c31567ba0c5ea14395e83a8cdf21c41668bb0d5fa24" +
                    "496e93b8dd072c51769bc0e50f34597ea3c8ed173c6186abd0f51f44698eb3d802274c7196bbe00a2f54799ec3e812375c81a6cb" +
                    "f01a3f6489aed3f822476c91b6db052a4f7499bee30d32577ca1c6eb153a5f84a9cef31d42678cb1d6fb001e2f61620200ff7c1f" +
                    "000100ffff46f00254686520656e642c2074686520656e642e"
            ).hexToByteArray()
    }
}
