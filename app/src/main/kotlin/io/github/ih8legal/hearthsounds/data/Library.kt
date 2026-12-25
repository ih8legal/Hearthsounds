package io.github.ih8legal.hearthsounds.data

import kotlinx.serialization.Serializable
import java.text.Normalizer

const val ALL_CARDS = "ALL"
const val ALL_CLASSES = "ALL"

/** The last mana filter covers this cost and everything above it. */
const val TOP_COST = 10

@Serializable
data class Filters(
    val costs: Set<Int> = emptySet(),
    val types: Set<String> = emptySet(),
    val rarities: Set<String> = emptySet(),
) {
    val isEmpty: Boolean get() = costs.isEmpty() && types.isEmpty() && rarities.isEmpty()

    fun matches(card: Card): Boolean =
        (costs.isEmpty() || card.cost?.coerceAtMost(TOP_COST) in costs) &&
            (types.isEmpty() || card.type in types) &&
            (rarities.isEmpty() || card.rarity in rarities)
}

/** A number on a card. */
enum class Stat(
    val of: (Card) -> Int?,
) {
    MANA(Card::cost),
    ATTACK(Card::attack),
    HEALTH(Card::health),
}

/** The orders that Blizzard's own card library has. */
enum class Sort(
    val stat: Stat? = null,
    private val down: Boolean = false,
) {
    MANA_UP(Stat.MANA),
    MANA_DOWN(Stat.MANA, down = true),
    NAME_UP,
    NAME_DOWN(down = true),
    ATTACK_UP(Stat.ATTACK),
    ATTACK_DOWN(Stat.ATTACK, down = true),
    HEALTH_UP(Stat.HEALTH),
    HEALTH_DOWN(Stat.HEALTH, down = true),
    NEWEST,
    ;

    /** Cards without the number come last both ways. Cards with the same number go by mana, then by name. */
    fun sort(cards: List<Card>): List<Card> {
        val byName = compareBy(Card::searchName)
        return when {
            this == NEWEST -> cards // The index already has them in this order.
            stat == null -> cards.sortedWith(if (down) byName.reversed() else byName)
            else ->
                cards.sortedWith(
                    compareBy<Card> { stat.of(it) == null }
                        .thenBy { (stat.of(it) ?: 0) * if (down) -1 else 1 }
                        .thenBy { it.cost ?: Int.MAX_VALUE }
                        .then(byName),
                )
        }
    }
}

data class ClassSection(
    val classId: String,
    val cards: List<Card>,
)

/** Lower case with accents, apostrophes and other marks removed, so "ghuun" finds "G'huun". */
fun searchKey(text: String): String =
    Normalizer
        .normalize(text, Normalizer.Form.NFD)
        .lowercase()
        .filter { it.isLetterOrDigit() || it == ' ' }
        .trim()

private fun Card.isIn(setId: String) = if (setId == ALL_CARDS) !copy else set == setId

private val classOrder = Names.classes.keys.withIndex().associate { (i, id) -> id to i }

private fun <T> Iterable<T>.inClassOrder(id: (T) -> String) = sortedBy { classOrder[id(it)] ?: Int.MAX_VALUE }

/** The classes that a set has cards for. */
fun CardIndex.classes(setId: String): List<String> =
    cards.filter { it.isIn(setId) }.flatMap(Card::classes).distinct().inClassOrder { it }

/** How many cards a set has for a class, or for all of them. */
fun CardIndex.count(
    setId: String,
    classId: String,
): Int = cards.count { it.isIn(setId) && (classId == ALL_CLASSES || classId in it.classes) }

/** The cards of a set that match, each once. */
fun CardIndex.matching(
    setId: String,
    query: String,
    filters: Filters,
): List<Card> {
    val words = searchKey(query).split(' ').filter(String::isNotEmpty)
    return cards.filter { card ->
        card.isIn(setId) && filters.matches(card) && words.all(card.searchName::contains)
    }
}

/** Matching cards grouped by class. A card with several classes is in each of them. */
fun CardIndex.sections(
    setId: String,
    query: String,
    filters: Filters,
    sort: Sort,
): List<ClassSection> =
    matching(setId, query, filters)
        .flatMap { card -> card.classes.map { it to card } }
        .groupBy({ it.first }, { it.second })
        .map { (classId, cards) -> ClassSection(classId, sort.sort(cards)) }
        .inClassOrder(ClassSection::classId)
