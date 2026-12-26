package io.github.ih8legal.hearthsounds.cards

/*
 * The game's own way to fit texts into their room. The rules are from the numbers in the game's files and from
 * comparing with Blizzard's own pictures of cards. All lengths in here are compared with the size of the letters.
 */

/** Letters of a font. */
interface Letters {
    /** The height of a line. */
    val high: Float

    fun width(letter: Char): Float
}

/** A part of a word that looks the same all over. */
data class Letterform(
    val letters: String,
    val bold: Boolean = false,
    val slanted: Boolean = false,
)

typealias Word = List<Letterform>

/** A text in its room: how large its letters are, and which words are on which line. */
class LaidOut(
    val size: Float,
    val lines: List<List<Word>>,
)

fun Letters.wordWidth(word: Word): Float = word.sumOf { form -> form.letters.sumOf { width(it).toDouble() } }.toFloat()

fun Letters.lineWidth(line: List<Word>): Float = line.sumOf { wordWidth(it).toDouble() }.toFloat() + width(' ') * (line.size - 1)

/** The height of a number of lines. [apart] is the distance between them, compared with the usual one. */
fun Letters.height(
    lines: Int,
    apart: Float,
): Float = ((lines - 1) * apart + 1) * high

/** A text with [FIXED] at the start has these lines and no others. */
private const val FIXED = "[x]"
private val MARKS = Regex("</?[bi]>| ")

/** Takes a card's text apart. The other lines can still become several. */
fun words(text: String): List<List<Word>> {
    var bold = false
    var slanted = false
    return text.removePrefix(FIXED).split('\n').map { line ->
        val words = mutableListOf(mutableListOf<Letterform>())
        var from = 0
        for (mark in MARKS.findAll(line) + null) {
            val letters = line.substring(from, mark?.range?.first ?: line.length)
            if (letters.isNotEmpty()) words.last() += Letterform(letters, bold, slanted)
            if (mark == null) break
            from = mark.range.last + 1
            when (mark.value) {
                "<b>", "</b>" -> bold = mark.value == "<b>"
                "<i>", "</i>" -> slanted = mark.value == "<i>"
                else -> words += mutableListOf<Letterform>()
            }
        }
        words.filter { it.isNotEmpty() }
    }
}

/** Fits a card's text into its room: it breaks lines, and makes the letters smaller until everything has its place. */
fun Letters.layOut(
    text: String,
    room: FrameText,
): LaidOut {
    val lines = words(text)
    val widest = lines.filter { it.isNotEmpty() }.maxOfOrNull(::lineWidth) ?: return LaidOut(room.size, emptyList())
    if (room.fills) {
        val size = minOf(room.size, room.height / height(lines.size, room.lines), room.width / widest)
        return LaidOut(size, lines)
    }
    val fixed = !room.wraps || text.startsWith(FIXED)
    val needed = if (room.wraps) widest else widest * ALMOST_ALL
    var size = room.size
    while (true) {
        val laidOut = if (fixed) lines else wrapped(lines, room, size)
        val narrow = !fixed || needed < room.width * room.share / size - A_HAIR
        val low = !room.wraps || height(laidOut.size, room.lines) <= room.height / size * MOST_OF_THE_ROOM
        if (room.smallest == null || (narrow && low) || size < room.smallest / 2) return LaidOut(size, laidOut)
        size *= SMALLER
    }
}

private fun Letters.wrapped(
    lines: List<List<Word>>,
    room: FrameText,
    size: Float,
): List<List<Word>> {
    val cut = room.cut
    if (cut == null || !room.cutAtTop) return wrapped(lines, room, size) { cut != null && (it + 1) * high > room.height / size * (1 - cut[1]) }
    // The upper corners are only in the way of a text that is high enough to get there.
    val free = wrapped(lines, room, size) { false }
    if (height(free.size, room.lines) <= room.height / size * (1 - cut[1])) return free
    return wrapped(lines, room, size) { it == 0 }
}

private fun Letters.wrapped(
    lines: List<List<Word>>,
    room: FrameText,
    size: Float,
    isShort: (Int) -> Boolean,
): List<List<Word>> {
    val space = width(' ')
    val all = room.width / size
    val out = mutableListOf<List<Word>>()
    for (line in lines) {
        var words = mutableListOf<Word>()
        var filled = 0f
        var goesOn = false // whether this isn't the first line that these words are on
        for (word in line) {
            val width = wordWidth(word)
            val most =
                when {
                    isShort(out.size) -> all * (1 - checkNotNull(room.cut)[0])
                    goesOn -> all - space
                    else -> all
                }
            if (words.isNotEmpty() && filled + space + width > most) {
                out += words
                words = mutableListOf()
                filled = 0f
                goesOn = true
            }
            filled += width + if (words.isEmpty()) 0f else space
            words += word
        }
        out += words
    }
    return out
}

/** What the size is multiplied by until a text fits. */
private const val SMALLER = 0.95f
private const val MOST_OF_THE_ROOM = 0.97f

/** So that a line that is exactly as wide as the room never fits, however the numbers were rounded. */
private const val A_HAIR = 0.0001f

/** Names may stick out a tiny bit. */
private const val ALMOST_ALL = 0.992f
