package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.data.ALL_CLASSES
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.ClassSection
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.data.Sort
import kotlinx.coroutines.flow.StateFlow

sealed interface IndexState {
    data object Loading : IndexState
    data object Failed : IndexState
    data class Ready(val index: CardIndex) : IndexState
}
data class Choice(val setId: String, val query: String = "", val filters: Filters = Filters(), val sort: Sort = Sort.MANA_UP)
data class Results(
    val choice: Choice,
    val pages: List<String>,
    private val sections: List<ClassSection>,
    private val total: Int,
) {
    fun sections(page: String): List<ClassSection> = if (page == ALL_CLASSES) sections else sections.filter { it.classId == page }
    fun count(page: String): Int = if (page == ALL_CLASSES) total else sections(page).sumOf { it.cards.size }
}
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
