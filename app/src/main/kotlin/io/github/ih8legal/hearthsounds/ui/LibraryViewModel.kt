package io.github.ih8legal.hearthsounds.ui

import android.app.Application
import android.content.Context
import androidx.core.content.edit
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.viewModelScope
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.data.ALL_CARDS
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.ClassSection
import io.github.ih8legal.hearthsounds.data.Filters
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
)

/** The cards for a [choice], which stays with them so the screen knows when they changed. */
data class Results(
    val choice: Choice,
    val sections: List<ClassSection>,
    val count: Int,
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

    private val gridState = MutableStateFlow(settings.getBoolean(KEY_GRID, true))
    val grid: StateFlow<Boolean> = gridState.asStateFlow()

    val results: StateFlow<Results?> =
        combine(indexState, choiceState.filterNotNull()) { index, choice -> index to choice }
            .mapLatest { (state, choice) ->
                val index = (state as? IndexState.Ready)?.index ?: return@mapLatest null
                Results(
                    choice,
                    index.sections(choice.setId, choice.query, choice.filters),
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
                            saved.get<String>(KEY_FILTERS)?.let { Json.decodeFromString<Filters>(it) } ?: Filters(),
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

    fun search(text: String) {
        saved[KEY_QUERY] = text
        choiceState.value = choiceState.value?.copy(query = text)
    }

    fun filter(filters: Filters) {
        saved[KEY_FILTERS] = Json.encodeToString(filters)
        choiceState.value = choiceState.value?.copy(filters = filters)
    }

    fun showGrid(grid: Boolean) {
        settings.edit { putBoolean(KEY_GRID, grid) }
        gridState.value = grid
    }

    private companion object {
        const val KEY_SET = "set"
        const val KEY_GRID = "grid"
        const val KEY_QUERY = "query"
        const val KEY_FILTERS = "filters"
    }
}
