package io.github.ih8legal.hearthsounds.data

import kotlinx.serialization.Serializable
import java.text.Normalizer

const val ALL_CARDS = "ALL"

/** The last mana filter covers this cost and everything above it. */
const val TOP_COST = 10

@Serializable
data class Filters(
    val classes: Set<String> = emptySet(),
    val costs: Set<Int> = emptySet(),
    val types: Set<String> = emptySet(),
    val rarities: Set<String> = emptySet(),
) {
    val isEmpty: Boolean get() = classes.isEmpty() && costs.isEmpty() && types.isEmpty() && rarities.isEmpty()

    fun matches(card: Card): Boolean =
        (classes.isEmpty() || card.classes.any(classes::contains)) &&
            (costs.isEmpty() || card.cost?.coerceAtMost(TOP_COST) in costs) &&
            (types.isEmpty() || card.type in types) &&
            (rarities.isEmpty() || card.rarity in rarities)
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

/** The cards of a set that match, each once. */
fun CardIndex.matching(
    setId: String,
    query: String,
    filters: Filters,
): List<Card> {
    val words = searchKey(query).split(' ').filter(String::isNotEmpty)
    return cards.filter { card ->
        (if (setId == ALL_CARDS) !card.copy else card.set == setId) &&
            filters.matches(card) &&
            (words.isEmpty() || searchKey(card.name).let { name -> words.all(name::contains) })
    }
}

/**
 * Matching cards grouped by class, lowest cost first and cards without a cost, such as heroes, last.
 * A card with several classes is in each of them.
 */
fun CardIndex.sections(
    setId: String,
    query: String,
    filters: Filters,
): List<ClassSection> {
    val order = Names.classes.keys.withIndex().associate { (i, id) -> id to i }
    return matching(setId, query, filters)
        .flatMap { card -> card.classes.map { it to card } }
        .filter { (classId, _) -> filters.classes.isEmpty() || classId in filters.classes }
        .groupBy({ it.first }, { it.second })
        .map { (classId, cards) -> ClassSection(classId, cards.sortedWith(compareBy({ it.cost ?: Int.MAX_VALUE }, { it.name }))) }
        .sortedBy { order[it.classId] ?: Int.MAX_VALUE }
}
