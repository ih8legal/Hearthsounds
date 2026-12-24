package io.github.ih8legal.hearthsounds.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.TextAutoSize
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import io.github.ih8legal.hearthsounds.R
import io.github.ih8legal.hearthsounds.art.artRequest
import io.github.ih8legal.hearthsounds.data.ALL_CARDS
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.data.Names
import io.github.ih8legal.hearthsounds.data.matching

private enum class Sheet { SETS, FILTERS }

@Composable
fun LibraryScreen(
    model: LibraryViewModel,
    onCard: (Card) -> Unit,
    onAbout: () -> Unit,
) {
    val state by model.index.collectAsStateWithLifecycle()
    val choice by model.choice.collectAsStateWithLifecycle()
    val results by model.results.collectAsStateWithLifecycle()
    val grid by model.grid.collectAsStateWithLifecycle()
    var sheet by rememberSaveable { mutableStateOf<Sheet?>(null) }

    val index = (state as? IndexState.Ready)?.index
    val chosen = choice
    if (index == null || chosen == null) {
        Box(Modifier.fillMaxSize().background(extraColors.bar), contentAlignment = Alignment.Center) {
            CompositionLocalProvider(LocalContentColor provides extraColors.onBar) {
                if (state is IndexState.Failed) {
                    Message(stringResource(R.string.load_failed), stringResource(R.string.load_failed_help))
                } else {
                    CircularProgressIndicator(color = extraColors.onBar)
                }
            }
        }
        return
    }

    val focus = LocalFocusManager.current

    /** Opens a sheet and puts the keyboard away, so it doesn't come back when the sheet closes. */
    fun open(which: Sheet) {
        focus.clearFocus()
        sheet = which
    }

    Column(Modifier.fillMaxSize().imePadding()) {
        Header(index, chosen, grid, model, onSets = { open(Sheet.SETS) }, onAbout = onAbout)
        FilterChips(chosen.filters) { open(Sheet.FILTERS) }
        results?.let { Cards(index, it, grid, onCard, onAllCards = { model.chooseSet(ALL_CARDS) }, Modifier.weight(1f)) }
    }

    when (sheet) {
        Sheet.SETS ->
            SetSheet(index, chosen.setId, onDismiss = { sheet = null }) {
                model.chooseSet(it)
                sheet = null
            }
        Sheet.FILTERS ->
            FilterSheet(
                chosen.filters,
                count = results?.count ?: 0,
                onChange = model::filter,
                onDismiss = { sheet = null },
            )
        null -> {}
    }
}

@Composable
private fun Header(
    index: CardIndex,
    choice: Choice,
    grid: Boolean,
    model: LibraryViewModel,
    onSets: () -> Unit,
    onAbout: () -> Unit,
) {
    val setName = index.set(choice.setId)?.name ?: stringResource(R.string.all_cards)
    // Counted once, not again for every letter typed.
    val all = remember(index) { index.matching(ALL_CARDS, "", Filters()).size }
    val total = index.set(choice.setId)?.count ?: all
    Surface(color = extraColors.bar, contentColor = extraColors.onBar) {
        Column(
            Modifier
                .fillMaxWidth()
                .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal))
                .padding(bottom = 16.dp),
        ) {
            Row(
                Modifier.fillMaxWidth().heightIn(min = 64.dp).padding(start = 4.dp, end = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val description = stringResource(R.string.change_set, setName)
                Box(Modifier.weight(1f)) {
                    Row(
                        Modifier
                            .clip(RoundedCornerShape(12.dp))
                            .clickable(onClick = onSets)
                            .heightIn(min = 48.dp)
                            .padding(horizontal = 12.dp)
                            .clearAndSetSemantics { contentDescription = description },
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        // Long set names shrink before they are cut off.
                        BasicText(
                            setName,
                            Modifier.weight(1f, fill = false),
                            style =
                                MaterialTheme.typography.headlineSmall.copy(
                                    color = extraColors.onBar,
                                    fontWeight = FontWeight.Medium,
                                ),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            autoSize = TextAutoSize.StepBased(minFontSize = 17.sp, maxFontSize = 24.sp, stepSize = 0.5.sp),
                        )
                        Icon(painterResource(R.drawable.ic_expand), null, Modifier.size(28.dp))
                    }
                }
                Row {
                    IconButton(onClick = { model.showGrid(!grid) }) {
                        Icon(
                            painterResource(if (grid) R.drawable.ic_list else R.drawable.ic_grid),
                            stringResource(if (grid) R.string.show_list else R.string.show_grid),
                        )
                    }
                    IconButton(onClick = onAbout) {
                        Icon(painterResource(R.drawable.ic_info), stringResource(R.string.about))
                    }
                }
            }
            SearchField(choice.query, stringResource(R.string.search_cards, total), model::search)
        }
    }
}

@Composable
private fun SearchField(
    query: String,
    hint: String,
    onChange: (String) -> Unit,
) {
    val focus = LocalFocusManager.current
    // Typing shows at once. The search itself follows a moment later on another thread.
    // The view model keeps the query, so this must not be saved a second time here.
    var text by remember { mutableStateOf(query) }
    val change = { new: String ->
        text = new
        onChange(new)
    }
    TextField(
        value = text,
        onValueChange = change,
        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
        placeholder = { Text(hint) },
        leadingIcon = { Icon(painterResource(R.drawable.ic_search), null) },
        trailingIcon = {
            if (text.isNotEmpty()) {
                IconButton(onClick = { change("") }) {
                    Icon(painterResource(R.drawable.ic_close), stringResource(R.string.clear_search))
                }
            }
        },
        singleLine = true,
        shape = CircleShape,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { focus.clearFocus() }),
        colors =
            TextFieldDefaults.colors(
                focusedContainerColor = extraColors.field,
                unfocusedContainerColor = extraColors.field,
                focusedIndicatorColor = Color.Transparent,
                unfocusedIndicatorColor = Color.Transparent,
            ),
    )
}

@Composable
private fun FilterChips(
    filters: Filters,
    onClick: () -> Unit,
) {
    Row(
        Modifier
            .horizontalScroll(rememberScrollState())
            .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))
            .padding(horizontal = 16.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Chip(stringResource(R.string.filter_class), filters.classes.map { Names.of(Names.classes, it) }, onClick)
        Chip(stringResource(R.string.filter_mana), filters.costs.sorted().map(::costLabel), onClick)
        Chip(stringResource(R.string.filter_type), filters.types.map { Names.of(Names.types, it) }, onClick)
        Chip(stringResource(R.string.filter_rarity), filters.rarities.map { Names.of(Names.rarities, it) }, onClick)
    }
}

@Composable
private fun Chip(
    name: String,
    chosen: List<String>,
    onClick: () -> Unit,
) {
    FilterChip(
        selected = chosen.isNotEmpty(),
        onClick = onClick,
        label = { Text(if (chosen.isEmpty()) name else "$name: ${chosen.joinToString()}", maxLines = 1) },
        trailingIcon = { Icon(painterResource(R.drawable.ic_expand), null, Modifier.size(18.dp)) },
    )
}

@Composable
private fun Cards(
    index: CardIndex,
    results: Results,
    grid: Boolean,
    onCard: (Card) -> Unit,
    onAllCards: () -> Unit,
    modifier: Modifier,
) {
    if (results.sections.isEmpty()) {
        Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Message(stringResource(R.string.no_matches), stringResource(R.string.no_matches_help))
                if (results.choice.setId != ALL_CARDS) {
                    Button(onClick = onAllCards) { Text(stringResource(R.string.search_all)) }
                }
            }
        }
        return
    }
    val scroll = rememberLazyGridState()
    // Start at the top for new results, but keep the place when coming back from a card.
    var shown by rememberSaveable { mutableStateOf(results.choice.toString()) }
    LaunchedEffect(results.choice) {
        if (shown != results.choice.toString()) {
            shown = results.choice.toString()
            scroll.scrollToItem(0)
        }
    }
    val bottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
    LazyVerticalGrid(
        columns = GridCells.Adaptive(if (grid) 156.dp else 320.dp),
        modifier = modifier.windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal)),
        state = scroll,
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = bottom + 24.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalArrangement = Arrangement.spacedBy(if (grid) 12.dp else 3.dp),
    ) {
        for (section in results.sections) {
            item(
                key = "class ${section.classId}",
                span = { GridItemSpan(maxLineSpan) },
                contentType = "class",
            ) {
                Text(
                    Names.of(Names.classes, section.classId),
                    Modifier.padding(top = 12.dp).semantics { heading() },
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Medium,
                    color = extraColors.heading,
                )
            }
            items(
                section.cards,
                key = { card -> "${section.classId} ${card.id}" },
                contentType = { grid },
            ) { card ->
                val art = index.artUrl(card.id)
                if (grid) CardTile(card, art) { onCard(card) } else CardRow(card, art) { onCard(card) }
            }
        }
    }
}

@Composable
private fun CardTile(
    card: Card,
    art: String,
    onClick: () -> Unit,
) {
    Surface(onClick = onClick, shape = RoundedCornerShape(16.dp), color = extraColors.card) {
        Column {
            Art(art, Modifier.fillMaxWidth().aspectRatio(1f))
            Row(
                Modifier.fillMaxWidth().heightIn(min = 52.dp).padding(start = 12.dp, end = 10.dp, top = 6.dp, bottom = 6.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                CardName(card.name, Modifier.weight(1f), lines = 2)
                ManaBadge(card.cost)
            }
        }
    }
}

@Composable
private fun CardRow(
    card: Card,
    art: String,
    onClick: () -> Unit,
) {
    Surface(onClick = onClick, shape = RoundedCornerShape(12.dp), color = extraColors.card) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 60.dp).padding(start = 6.dp, end = 14.dp),
            horizontalArrangement = Arrangement.spacedBy(14.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Art(art, Modifier.size(48.dp).clip(RoundedCornerShape(8.dp)), thumbnail = true)
            CardName(card.name, Modifier.weight(1f), lines = 1)
            ManaBadge(card.cost)
        }
    }
}

@Composable
private fun CardName(
    name: String,
    modifier: Modifier,
    lines: Int,
) {
    Text(
        name,
        modifier,
        fontSize = 16.sp,
        lineHeight = 20.sp,
        fontWeight = FontWeight.Medium,
        maxLines = lines,
        overflow = TextOverflow.Ellipsis,
    )
}

/** The art is decoration here: the card's name is always next to it. */
@Composable
fun Art(
    url: String,
    modifier: Modifier,
    thumbnail: Boolean = false,
) {
    AsyncImage(
        model = artRequest(LocalContext.current, url, thumbnail),
        contentDescription = null,
        modifier = modifier.background(MaterialTheme.colorScheme.surfaceVariant),
        contentScale = ContentScale.Crop,
    )
}

@Composable
fun ManaBadge(cost: Int?) {
    if (cost == null) return
    val description = stringResource(R.string.costs_mana, cost)
    Box(
        Modifier
            .size(30.dp)
            .background(extraColors.mana, CircleShape)
            .clearAndSetSemantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        Text(
            cost.toString(),
            color = extraColors.onMana,
            fontSize = 16.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
        )
    }
}

@Composable
fun Message(
    title: String,
    help: String,
) {
    Column(
        Modifier.padding(32.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(title, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
        Text(help, style = MaterialTheme.typography.bodyLarge, textAlign = TextAlign.Center)
    }
}
