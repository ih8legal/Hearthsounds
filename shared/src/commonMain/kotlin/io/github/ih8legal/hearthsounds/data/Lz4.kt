package io.github.ih8legal.hearthsounds.data

import io.github.ih8legal.hearthsounds.data.IOException

/** Unpacks LZ4 blocks. The game packs some of its files with it, and Android has no decoder for it. */
object Lz4 {
    /** Unpacks one whole block from [packed] into [out], which must have exactly the right room for it. */
    fun unpack(
        packed: ByteArray,
        packedStart: Int,
        packedEnd: Int,
        out: ByteArray,
        outStart: Int,
        outEnd: Int,
    ) {
        var from = packedStart
        var to = outStart

        fun byte(): Int {
            if (from >= packedEnd) throw IOException("The packed data stops too early")
            return packed[from++].toInt() and 0xFF
        }

        /** Lengths of 15 and up go on in the next bytes. */
        fun length(short: Int): Int {
            var length = short
            if (short == 15) {
                do {
                    val more = byte()
                    length += more
                } while (more == 255)
            }
            return length
        }

        while (from < packedEnd) {
            val lengths = byte()
            // First some bytes to take as they are...
            val plain = length(lengths shr 4)
            if (plain > packedEnd - from || plain > outEnd - to) throw IOException("The packed data is damaged")
            packed.copyInto(out, to, from, from + plain)
            from += plain
            to += plain
            if (from == packedEnd) break
            // ...then a stretch that was seen before. It may overlap what it is making.
            val back = byte() or (byte() shl 8)
            val again = length(lengths and 15) + 4
            if (back == 0 || back > to - outStart || again > outEnd - to) throw IOException("The packed data is damaged")
            repeat(again) {
                out[to] = out[to - back]
                to++
            }
        }
        if (to != outEnd) throw IOException("The packed data has the wrong size")
    }
}
