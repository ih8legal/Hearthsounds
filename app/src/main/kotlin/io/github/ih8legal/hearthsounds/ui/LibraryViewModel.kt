package io.github.ih8legal.hearthsounds.ui

import android.app.Application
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

class LibraryViewModel(
    app: Application,
    private val saved: SavedStateHandle,
) : AndroidViewModel(app), LibraryModel {
    private val settings = (app as App).librarySettings

    private val indexState = MutableStateFlow<IndexState>(IndexState.Loading)
    override val index: StateFlow<IndexState> = indexState.asStateFlow()

    private val choiceState = MutableStateFlow<Choice?>(null)
    override val choice: StateFlow<Choice?> = choiceState.asStateFlow()

    /** The page that was looked at last. The chosen set may not have it. */
    override val page: StateFlow<String> = saved.getStateFlow(KEY_PAGE, ALL_CLASSES)

    private val gridState = MutableStateFlow(settings.boolean(KEY_GRID, true))
    override val grid: StateFlow<Boolean> = gridState.asStateFlow()

    /** If cards come with everything there is to know about them, or null if the person wasn't asked yet. */
    private val detailsState = MutableStateFlow(if (settings.has(KEY_DETAILS)) settings.boolean(KEY_DETAILS, false) else null)
    override val details: StateFlow<Boolean?> = detailsState.asStateFlow()

    private val openingState = MutableStateFlow(Opening(settings.boolean(KEY_SLAMS, true), settings.boolean(KEY_ENTRANCES, true)))
    override val opening: StateFlow<Opening> = openingState.asStateFlow()

    override val results: StateFlow<Results?> =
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
                            index.setOrFirst(settings.string(KEY_SET)),
                            saved.get<String>(KEY_QUERY).orEmpty(),
                            saved.get<String>(KEY_FILTERS)?.let { json.decodeFromString<Filters>(it) } ?: Filters(),
                            Sort.entries.find { it.name == settings.string(KEY_SORT) } ?: Sort.MANA_UP,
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

    override fun chooseSet(id: String) {
        settings.putString(KEY_SET, id)
        choiceState.value = choiceState.value?.copy(setId = id)
    }

    override fun choosePage(page: String) {
        saved[KEY_PAGE] = page
    }

    override fun search(text: String) {
        saved[KEY_QUERY] = text
        choiceState.value = choiceState.value?.copy(query = text)
    }

    override fun filter(filters: Filters) {
        saved[KEY_FILTERS] = json.encodeToString(filters)
        choiceState.value = choiceState.value?.copy(filters = filters)
    }

    override fun sort(sort: Sort) {
        settings.putString(KEY_SORT, sort.name)
        choiceState.value = choiceState.value?.copy(sort = sort)
    }

    override fun showGrid(grid: Boolean) {
        settings.putBoolean(KEY_GRID, grid)
        gridState.value = grid
    }

    override fun showDetails(details: Boolean) {
        settings.putBoolean(KEY_DETAILS, details)
        detailsState.value = details
    }

    override fun openLike(opening: Opening) {
        settings.putBoolean(KEY_SLAMS, opening.slams)
        settings.putBoolean(KEY_ENTRANCES, opening.sounds)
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
