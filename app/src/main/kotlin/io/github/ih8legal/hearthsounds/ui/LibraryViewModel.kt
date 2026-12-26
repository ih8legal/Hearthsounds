package io.github.ih8legal.hearthsounds.ui

import android.app.Application
import android.content.Context
import androidx.core.content.edit
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.viewModelScope
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.data.ALL_CARDS
import io.github.ih8legal.hearthsounds.data.ALL_CLASSES
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.ClassSection
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.data.Sort
import io.github.ih8legal.hearthsounds.data.classes
import io.github.ih8legal.hearthsounds.data.matching
import io.github.ih8legal.hearthsounds.data.sections
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.mapLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json

sealed interface IndexState {
    data object Loading : IndexState

    data object Failed : IndexState

    data class Ready(
        val index: CardIndex,
    ) : IndexState
}

/** What the person asked to see. */
data class Choice(
    val setId: String,
    val query: String = "",
    val filters: Filters = Filters(),
    val sort: Sort = Sort.MANA_UP,
)

/** The cards for a [choice], which stays with them so the screen knows when they changed. */
data class Results(
    val choice: Choice,
    /** All classes together, then each class that the set has cards for. The search and the filters don't change them. */
    val pages: List<String>,
    private val sections: List<ClassSection>,
    private val total: Int,
) {
    fun sections(page: String): List<ClassSection> =
        if (page == ALL_CLASSES) sections else sections.filter { it.classId == page }

    /** A card with several classes counts once. */
    fun count(page: String): Int = if (page == ALL_CLASSES) total else sections(page).sumOf { it.cards.size }
}

/**
 * What happens when a whole card is opened in the library.
 *
 * @property slams if it slams down on its page
 * @property sounds if its entrance can be heard then
 */
data class Opening(
    val slams: Boolean,
    val sounds: Boolean,
)

@OptIn(ExperimentalCoroutinesApi::class)
class LibraryViewModel(
    app: Application,
    private val saved: SavedStateHandle,
) : AndroidViewModel(app) {
    private val settings = app.getSharedPreferences("library", Context.MODE_PRIVATE)

    private val indexState = MutableStateFlow<IndexState>(IndexState.Loading)
    val index: StateFlow<IndexState> = indexState.asStateFlow()

    private val choiceState = MutableStateFlow<Choice?>(null)
    val choice: StateFlow<Choice?> = choiceState.asStateFlow()

    /** The page that was looked at last. The chosen set may not have it. */
    val page: StateFlow<String> = saved.getStateFlow(KEY_PAGE, ALL_CLASSES)

    private val gridState = MutableStateFlow(settings.getBoolean(KEY_GRID, true))
    val grid: StateFlow<Boolean> = gridState.asStateFlow()

    /** If cards come with everything there is to know about them, or null if the person wasn't asked yet. */
    private val detailsState = MutableStateFlow(if (settings.contains(KEY_DETAILS)) settings.getBoolean(KEY_DETAILS, false) else null)
    val details: StateFlow<Boolean?> = detailsState.asStateFlow()

    private val openingState = MutableStateFlow(Opening(settings.getBoolean(KEY_SLAMS, true), settings.getBoolean(KEY_ENTRANCES, true)))
    val opening: StateFlow<Opening> = openingState.asStateFlow()

    val results: StateFlow<Results?> =
        combine(indexState, choiceState.filterNotNull()) { index, choice -> index to choice }
            .mapLatest { (state, choice) ->
                val index = (state as? IndexState.Ready)?.index ?: return@mapLatest null
                val classes = index.classes(choice.setId)
                Results(
                    choice,
                    // A set with one class has nothing to separate.
                    listOf(ALL_CLASSES) + if (classes.size > 1) classes else emptyList(),
                    index.sections(choice.setId, choice.query, choice.filters, choice.sort),
                    index.matching(choice.setId, choice.query, choice.filters).size,
                )
            }.flowOn(Dispatchers.Default)
            .stateIn(viewModelScope, SharingStarted.Eagerly, null)

    init {
        viewModelScope.launch {
            val repository = (app as App).repository
            repository.load().fold(
                onSuccess = { index ->
                    // Android can close the app in the background. The search and filters come back after that.
                    choiceState.value =
                        Choice(
                            index.setOrFirst(settings.getString(KEY_SET, null)),
                            saved.get<String>(KEY_QUERY).orEmpty(),
                            saved.get<String>(KEY_FILTERS)?.let { json.decodeFromString<Filters>(it) } ?: Filters(),
                            Sort.entries.find { it.name == settings.getString(KEY_SORT, null) } ?: Sort.MANA_UP,
                        )
                    indexState.value = IndexState.Ready(index)
                    repository.refresh(index)?.let(::replace)
                },
                onFailure = { indexState.value = IndexState.Failed },
            )
        }
    }

    /** Swaps in a newer list. The person stays where they are. */
    private fun replace(index: CardIndex) {
        choiceState.value = choiceState.value?.let { it.copy(setId = index.setOrFirst(it.setId)) }
        indexState.value = IndexState.Ready(index)
    }

    private fun CardIndex.setOrFirst(id: String?): String =
        id?.takeIf { it == ALL_CARDS || set(it) != null } ?: sets.firstOrNull()?.id ?: ALL_CARDS

    fun chooseSet(id: String) {
        settings.edit { putString(KEY_SET, id) }
        choiceState.value = choiceState.value?.copy(setId = id)
    }

    fun choosePage(page: String) {
        saved[KEY_PAGE] = page
    }

    fun search(text: String) {
        saved[KEY_QUERY] = text
        choiceState.value = choiceState.value?.copy(query = text)
    }

    fun filter(filters: Filters) {
        saved[KEY_FILTERS] = json.encodeToString(filters)
        choiceState.value = choiceState.value?.copy(filters = filters)
    }

    fun sort(sort: Sort) {
        settings.edit { putString(KEY_SORT, sort.name) }
        choiceState.value = choiceState.value?.copy(sort = sort)
    }

    fun showGrid(grid: Boolean) {
        settings.edit { putBoolean(KEY_GRID, grid) }
        gridState.value = grid
    }

    fun showDetails(details: Boolean) {
        settings.edit { putBoolean(KEY_DETAILS, details) }
        detailsState.value = details
    }

    fun openLike(opening: Opening) {
        settings.edit {
            putBoolean(KEY_SLAMS, opening.slams)
            putBoolean(KEY_ENTRANCES, opening.sounds)
        }
        openingState.value = opening
    }

    private companion object {
        const val KEY_SLAMS = "slams"
        const val KEY_ENTRANCES = "entrances"
        const val KEY_SET = "set"
        const val KEY_GRID = "grid"
        const val KEY_DETAILS = "details"
        const val KEY_SORT = "sort"
        const val KEY_PAGE = "page"
        const val KEY_QUERY = "query"
        const val KEY_FILTERS = "filters"

        /** Filters can come from the version of the app before an update, which may have had others. */
        val json = Json { ignoreUnknownKeys = true }
    }
}
