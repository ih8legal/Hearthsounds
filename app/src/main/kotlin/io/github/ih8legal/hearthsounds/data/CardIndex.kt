package io.github.ih8legal.hearthsounds.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** The file made by tools/build_index.py. Field names must match it. */
@Serializable
data class CardIndex(
    val schema: Int,
    val built: String,
    val art: String,
    val groups: List<String>,
    val sets: List<CardSet>,
    /** The newest first. */
    val cards: List<Card>,
    val game: GameFiles,
    /** The start of the SHA-1 of the file that says how to draw whole cards. */
    val frames: String = "",
    /** The same for the scenes on diamond cards. */
    val models: String = "",
    /** The files with what the game plays when a cheap, a dearer and an expensive minion land on the board. */
    val landings: List<String> = emptyList(),
) {
    private val byId: Map<String, Card> by lazy { cards.associateBy { it.id } }

    fun card(id: String): Card? = byId[id]

    fun set(id: String): CardSet? = sets.firstOrNull { it.id == id }

    fun artUrl(cardId: String): String = art.replace("{id}", cardId)
}

@Serializable
data class CardSet(
    val id: String,
    val name: String,
    val year: Int,
    val group: SetGroup,
    val count: Int,
    /** The start of the SHA-1 of the file that says how to draw the set's golden and signature art. */
    val art: String? = null,
)

@Serializable
enum class SetGroup {
    @SerialName("standard")
    STANDARD,

    @SerialName("wild")
    WILD,

    @SerialName("heroes")
    HEROES,
}

@Serializable
data class Card(
    val id: String,
    val name: String,
    val set: String,
    val classes: List<String>,
    val type: String,
    val rarity: String,
    val cost: Int? = null,
    val attack: Int? = null,
    /** Of a weapon or location, this is its durability. */
    val health: Int? = null,
    val armor: Int? = null,
    /**
     * What the card does. It can have <b> and <i> in it, line breaks where the card has them, and spaces that keep words
     * together. If it starts with [x], the card has these lines and no others.
     */
    val text: String? = null,
    /** A minion's types, such as DRAGON, or a spell's school. */
    val kinds: List<String> = emptyList(),
    /** What a Death Knight's card needs, such as "2 Blood, 1 Frost". */
    val runes: String? = null,
    val flavor: String? = null,
    val artist: String? = null,
    /** A reprint of a card that is also in the index under its first set. */
    val copy: Boolean = false,
    /** Its other versions, "golden", "signature" or "diamond". */
    val versions: List<String> = emptyList(),
    /** The name of the file that says how it comes into play, if it does that in its own way. */
    val scene: String? = null,
    /** A line for each row on the card's page, with tabs in it. */
    @SerialName("sounds") private val rows: String = "",
    /**
     * A line for each file that waits before it starts, is turned down, or is over before its end: with seconds, volume,
     * and maybe how many seconds it lasts. This is only for what is heard together when the card is played.
     */
    @SerialName("starts") private val startRows: String = "",
) {
    /** The [text] without what is only there for its place on the card. */
    val plainText: String? by lazy { text?.removePrefix("[x]")?.replace(SPACES, " ")?.trim() }

    /** The name without marks, for searching and for the alphabet. */
    val searchName: String by lazy { searchKey(name) }

    /** Sorting out all 55,000 rows takes a moment, so each card's wait until someone opens it. */
    val sounds: List<CardSound> by lazy {
        rows.lines().mapNotNull { row ->
            val parts = row.split('\t')
            val group = parts.first().toIntOrNull()
            when {
                group == null || parts.size < 3 -> null
                parts[1] in TOGETHER -> CardSound(group, parts[1], parts.drop(2), starts())
                else -> CardSound(group, parts[1], parts.drop(2))
            }
        }
    }

    private fun starts(): Map<String, SoundStart> =
        startRows
            .lines()
            .map { it.split('\t') }
            .filter { it.size >= 3 }
            .associate { row ->
                val (file, seconds, volume) = row
                val lasts = row.getOrNull(3)?.within(0f..LONGEST_SOUND)
                // The rest of the card has to work even if there is nonsense in here.
                file to SoundStart(seconds.within(0f..LONGEST_WAIT) ?: 0f, volume.within(0f..1f) ?: 1f, lasts)
            }

    private fun String.within(range: ClosedFloatingPointRange<Float>): Float? = toFloatOrNull()?.takeIf { it in range }

    /** What is heard when the card is played: its voice and its music together, or whichever of them it has. Spells have effects. */
    val entrance: CardSound? get() = ENTRANCES.firstNotNullOfOrNull { name -> sounds.find { it.group == 0 && it.label == name } }
}

/** The names of the rows with everything that is heard at once when a card is played: a minion or a spell. */
private val TOGETHER = listOf("Entrance", "Cast")

/** In seconds. The longest one in the game is 2.5. */
private const val LONGEST_WAIT = 10f
private const val LONGEST_SOUND = 60f

/** The names of the rows with it, the best one first. The game picks one of the numbered ones at random. */
private val ENTRANCES = TOGETHER + listOf("Play", "Play 1", "Music", "Music 1")

private val SPACES = Regex("[\\s\u00a0]+")

/** One row on a card's page. The files play together. */
data class CardSound(
    val group: Int,
    val label: String,
    val files: List<String>,
    /** For the files that don't start right away and as loud as they are. */
    val starts: Map<String, SoundStart> = emptyMap(),
)

/** When one of several sounds starts, and how loud it is, from 0 to 1. */
data class SoundStart(
    val seconds: Float = 0f,
    val volume: Float = 1f,
    /** How many seconds of it there are, if that isn't all of it. */
    val lasts: Float? = null,
)
