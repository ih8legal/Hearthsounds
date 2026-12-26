package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.data.ALL_CARDS
import io.github.ih8legal.hearthsounds.data.ALL_CLASSES
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.data.Sort
import io.github.ih8legal.hearthsounds.data.classes
import io.github.ih8legal.hearthsounds.data.matching
import io.github.ih8legal.hearthsounds.data.sections
import io.github.ih8legal.hearthsounds.platform.CardIndexRepository
import kotlinx.coroutines.CoroutineScope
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

@OptIn(ExperimentalCoroutinesApi::class)
class BrowserLibraryModel(
    private val repository: CardIndexRepository,
    private val settings: LibrarySettings,
    scope: CoroutineScope,
) : LibraryModel {
    private val indexState = MutableStateFlow<IndexState>(IndexState.Loading)
    override val index: StateFlow<IndexState> = indexState.asStateFlow()
    private val choiceState = MutableStateFlow<Choice?>(null)
    override val choice: StateFlow<Choice?> = choiceState.asStateFlow()
    private val pageState = MutableStateFlow(settings.string(KEY_PAGE) ?: ALL_CLASSES)
    override val page: StateFlow<String> = pageState.asStateFlow()
    private val gridState = MutableStateFlow(settings.boolean(KEY_GRID, true))
    override val grid: StateFlow<Boolean> = gridState.asStateFlow()
    private val detailsState = MutableStateFlow(false)
    override val details: StateFlow<Boolean?> = detailsState.asStateFlow()
    private val openingState = MutableStateFlow(Opening(false, true))
    override val opening: StateFlow<Opening> = openingState.asStateFlow()
    override val results: StateFlow<Results?> =
        combine(indexState, choiceState.filterNotNull()) { state, choice -> state to choice }
            .mapLatest { (state, choice) ->
                val index = (state as? IndexState.Ready)?.index ?: return@mapLatest null
                val classes = index.classes(choice.setId)
                Results(
                    choice,
                    listOf(ALL_CLASSES) + if (classes.size > 1) classes else emptyList(),
                    index.sections(choice.setId, choice.query, choice.filters, choice.sort),
                    index.matching(choice.setId, choice.query, choice.filters).size,
                )
            }.flowOn(Dispatchers.Default)
            .stateIn(scope, SharingStarted.Eagerly, null)

    init {
        scope.launch {
            repository.load().fold(
                onSuccess = { index ->
                    val filters = settings.string(KEY_FILTERS)?.let { runCatching { json.decodeFromString<Filters>(it) }.getOrNull() } ?: Filters()
                    choiceState.value = Choice(
                        index.setOrFirst(settings.string(KEY_SET)),
                        settings.string(KEY_QUERY).orEmpty(),
                        filters,
                        Sort.entries.find { it.name == settings.string(KEY_SORT) } ?: Sort.MANA_UP,
                    )
                    indexState.value = IndexState.Ready(index)
                    repository.refresh(index)?.let(::replace)
                },
                onFailure = { indexState.value = IndexState.Failed },
            )
        }
    }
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
        pageState.value = page
        settings.putString(KEY_PAGE, page)
    }
    override fun search(text: String) {
        settings.putString(KEY_QUERY, text)
        choiceState.value = choiceState.value?.copy(query = text)
    }
    override fun filter(filters: Filters) {
        settings.putString(KEY_FILTERS, json.encodeToString(filters))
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
        detailsState.value = details
    }
    override fun openLike(opening: Opening) {
        openingState.value = opening
    }
    private companion object {
        const val KEY_SET = "set"
        const val KEY_GRID = "grid"
        const val KEY_SORT = "sort"
        const val KEY_PAGE = "page"
        const val KEY_QUERY = "query"
        const val KEY_FILTERS = "filters"
        val json = Json { ignoreUnknownKeys = true }
    }
}
