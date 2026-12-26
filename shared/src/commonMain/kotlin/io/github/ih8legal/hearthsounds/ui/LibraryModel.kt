package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.data.ALL_CLASSES
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.data.Sort
import kotlinx.coroutines.flow.StateFlow

sealed interface IndexState {
    data object Loading : IndexState
    data object Failed : IndexState
    data class Ready(val index: CardIndex) : IndexState
}
data class Choice(val setId: String, val query: String = "", val filters: Filters = Filters(), val sort: Sort = Sort.MANA_UP)
/** The cards for a [choice], which stays with them so the screen knows when they changed. */
data class Results(
    val choice: Choice,
    /** All classes together, then each class that the set has cards for. The search and the filters don't change them. */
    val pages: List<String>,
    /** All that match, in the chosen order. */
    private val cards: List<Card>,
) {
    /** A card with several classes is on the page of each of them. */
    fun cards(page: String): List<Card> = if (page == ALL_CLASSES) cards else cards.filter { page in it.classes }

    fun count(page: String): Int = cards(page).size
}

/**
 * What happens when a whole card is opened in the library.
 *
 * @property slams if it slams down on its page
 * @property sounds if its entrance can be heard then
 */
data class Opening(val slams: Boolean, val sounds: Boolean)
interface LibraryModel {
    val index: StateFlow<IndexState>
    val choice: StateFlow<Choice?>
    val results: StateFlow<Results?>
    val page: StateFlow<String>
    val grid: StateFlow<Boolean>
    val details: StateFlow<Boolean?>
    val opening: StateFlow<Opening>
    fun chooseSet(id: String)
    fun choosePage(page: String)
    fun search(text: String)
    fun filter(filters: Filters)
    fun sort(sort: Sort)
    fun showGrid(grid: Boolean)
    fun showDetails(details: Boolean)
    fun openLike(opening: Opening)
}
