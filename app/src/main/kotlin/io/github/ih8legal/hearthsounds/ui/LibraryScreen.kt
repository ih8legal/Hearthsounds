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
import androidx.compose.foundation.layout.height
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
import androidx.compose.foundation.lazy.grid.LazyGridItemSpanScope
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.TextAutoSize
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AssistChip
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
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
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
import io.github.ih8legal.hearthsounds.data.ALL_CLASSES
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.Names
import io.github.ih8legal.hearthsounds.data.Stat
import io.github.ih8legal.hearthsounds.data.count
import kotlinx.coroutines.launch

private enum class Sheet { SETS, SORT, FILTERS }

/** On a phone lying on its side, less height than this is left for the whole app. */
private val SHORT = 480.dp

@Composable
fun LibraryScreen(
    model: LibraryViewModel,
    onCard: (Card) -> Unit,
    onAbout: () -> Unit,
) {
    val state by model.index.collectAsStateWithLifecycle()
    val choice by model.choice.collectAsStateWithLifecycle()
    val results by model.results.collectAsStateWithLifecycle()
    val lastPage by model.page.collectAsStateWithLifecycle()
    val grid by model.grid.collectAsStateWithLifecycle()
    var sheet by rememberSaveable { mutableStateOf<Sheet?>(null) }

    val index = (state as? IndexState.Ready)?.index
    val chosen = choice
    val found = results
    if (index == null || chosen == null || found == null) {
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

    val short = with(LocalDensity.current) { LocalWindowInfo.current.containerSize.height.toDp() } < SHORT
    val page = lastPage.takeIf(found.pages::contains) ?: ALL_CLASSES
    Column(Modifier.fillMaxSize().imePadding()) {
        Header(index, found, page, grid, short, model, onSets = { open(Sheet.SETS) }, onAbout = onAbout)
        // Another set has other pages, so it starts with a new pager.
        val pages = found.pages
        key(found.choice.setId, pages) {
            val pager = rememberPagerState(pages.indexOf(page)) { pages.size }
            val scope = rememberCoroutineScope()
            val turnTo = { to: Int ->
                scope.launch { pager.animateScrollToPage(to) }
                Unit
            }
            val known by rememberUpdatedState(page)
            LaunchedEffect(pager) {
                snapshotFlow { pages[pager.settledPage] }.collect { if (it != known) model.choosePage(it) }
            }
            if (pages.size > 1) ClassTabs(index, pages, pager.targetPage, short, turnTo)
            Chips(chosen, onSort = { open(Sheet.SORT) }, onFilter = { open(Sheet.FILTERS) })
            HorizontalPager(pager, Modifier.weight(1f)) {
                Cards(
                    index,
                    found,
                    pages[it],
                    grid,
                    onCard,
                    onAllClasses = { turnTo(0) },
                    onAllCards = {
                        model.choosePage(ALL_CLASSES)
                        model.chooseSet(ALL_CARDS)
                    },
                )
            }
        }
    }

    when (sheet) {
        Sheet.SETS ->
            SetSheet(index, chosen.setId, onDismiss = { sheet = null }) {
                model.chooseSet(it)
                sheet = null
            }
        Sheet.SORT ->
            SortSheet(chosen.sort, onDismiss = { sheet = null }) {
                model.sort(it)
                sheet = null
            }
        Sheet.FILTERS ->
            FilterSheet(
                chosen.filters,
                count = found.count(page),
                onChange = model::filter,
                onDismiss = { sheet = null },
            )
        null -> {}
    }
}

@Composable
private fun Header(
    index: CardIndex,
    results: Results,
    page: String,
    grid: Boolean,
    short: Boolean,
    model: LibraryViewModel,
    onSets: () -> Unit,
    onAbout: () -> Unit,
) {
    val setId = results.choice.setId
    // Counted once, not again for every letter typed.
    val total = remember(index, setId, page) { index.count(setId, page) }
    val hint =
        if (page == ALL_CLASSES) {
            stringResource(R.string.search_cards, total)
        } else {
            pluralStringResource(R.plurals.search_class, total, total, className(page))
        }
    Surface(color = extraColors.bar, contentColor = extraColors.onBar) {
        Column(
            Modifier
                .fillMaxWidth()
                .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal))
                .padding(bottom = if (results.pages.size > 1) 4.dp else 16.dp),
        ) {
            Row(
                Modifier.fillMaxWidth().heightIn(min = 64.dp).padding(start = 4.dp, end = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                SetName(index.set(setId)?.name ?: stringResource(R.string.all_cards), onSets, Modifier.weight(1f))
                if (short) SearchField(results.choice.query, hint, Modifier.weight(1f), model::search)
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
            if (!short) {
                SearchField(results.choice.query, hint, Modifier.fillMaxWidth().padding(horizontal = 16.dp), model::search)
            }
        }
    }
}

@Composable
private fun SetName(
    name: String,
    onClick: () -> Unit,
    modifier: Modifier,
) {
    val description = stringResource(R.string.change_set, name)
    Box(modifier) {
        Row(
            Modifier
                .clip(RoundedCornerShape(12.dp))
                .clickable(onClick = onClick)
                .heightIn(min = 48.dp)
                .padding(horizontal = 12.dp)
                .clearAndSetSemantics { contentDescription = description },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            // Long set names shrink before they are cut off.
            BasicText(
                name,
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
}

@Composable
private fun SearchField(
    query: String,
    hint: String,
    modifier: Modifier,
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
        modifier = modifier,
        placeholder = { Text(hint, maxLines = 1, overflow = TextOverflow.Ellipsis) },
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
private fun Chips(
    choice: Choice,
    onSort: () -> Unit,
    onFilter: () -> Unit,
) {
    val filters = choice.filters
    Row(
        Modifier
            .horizontalScroll(rememberScrollState())
            .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))
            .padding(horizontal = 16.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        AssistChip(
            onClick = onSort,
            label = { Text(stringResource(choice.sort.label), maxLines = 1) },
            leadingIcon = { Icon(painterResource(R.drawable.ic_sort), stringResource(R.string.sort), Modifier.size(18.dp)) },
        )
        VerticalDivider(Modifier.height(24.dp))
        Chip(stringResource(R.string.filter_mana), filters.costs.sorted().map(::costLabel), onFilter)
        Chip(stringResource(R.string.filter_type), filters.types.map { Names.of(Names.types, it) }, onFilter)
        Chip(stringResource(R.string.filter_rarity), filters.rarities.map { Names.of(Names.rarities, it) }, onFilter)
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

/** One page of cards: those of a class, or of all classes with a heading for each. */
@Composable
private fun Cards(
    index: CardIndex,
    results: Results,
    page: String,
    grid: Boolean,
    onCard: (Card) -> Unit,
    onAllClasses: () -> Unit,
    onAllCards: () -> Unit,
) {
    val sections = results.sections(page)
    if (sections.isEmpty()) {
        NoCards(results, page, onAllClasses, onAllCards)
        return
    }
    // Other results start at the top, but the place is kept when coming back from a card or another page.
    val scroll = key(results.choice.toString()) { rememberLazyGridState() }
    val bottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
    val wide: LazyGridItemSpanScope.() -> GridItemSpan = { GridItemSpan(maxLineSpan) }
    LazyVerticalGrid(
        columns = GridCells.Adaptive(if (grid) 156.dp else 320.dp),
        modifier = Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal)),
        state = scroll,
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = bottom + 24.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalArrangement = Arrangement.spacedBy(if (grid) 12.dp else 3.dp),
    ) {
        for (section in sections) {
            if (page == ALL_CLASSES) {
                stickyHeader(key = "class ${section.classId}", contentType = "class") { ClassHeading(index, section) }
            }
            items(
                section.cards,
                key = { card -> "${section.classId} ${card.id}" },
                contentType = { grid },
            ) { card ->
                val art = index.artUrl(card.id)
                val stat = results.choice.sort.stat ?: Stat.MANA
                if (grid) CardTile(card, art, stat) { onCard(card) } else CardRow(card, art, stat) { onCard(card) }
            }
        }
        item(key = "notice", span = wide, contentType = "notice") { Notice(Modifier.padding(top = 24.dp)) }
    }
}

@Composable
private fun NoCards(
    results: Results,
    page: String,
    onAllClasses: () -> Unit,
    onAllCards: () -> Unit,
) {
    // It can scroll, because the keyboard may leave little room.
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Message(
            if (page == ALL_CLASSES) {
                stringResource(R.string.no_matches)
            } else {
                stringResource(R.string.no_class_matches, className(page))
            },
            stringResource(R.string.no_matches_help),
        )
        if (results.count(ALL_CLASSES) > 0) {
            Button(onClick = onAllClasses) { Text(stringResource(R.string.look_in_all_classes)) }
        } else if (results.choice.setId != ALL_CARDS) {
            Button(onClick = onAllCards) { Text(stringResource(R.string.search_all)) }
        }
        Notice(Modifier.padding(top = 32.dp, bottom = 16.dp))
    }
}

@Composable
private fun CardTile(
    card: Card,
    art: String,
    stat: Stat,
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
                StatBadge(card, stat)
            }
        }
    }
}

@Composable
private fun CardRow(
    card: Card,
    art: String,
    stat: Stat,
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
            StatBadge(card, stat)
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

/** The number that the cards are sorted by. */
@Composable
private fun StatBadge(
    card: Card,
    stat: Stat,
) {
    val number = stat.of(card) ?: return
    val (text, color, onColor) =
        when (stat) {
            Stat.MANA -> Triple(R.string.costs_mana, extraColors.mana, extraColors.onMana)
            Stat.ATTACK -> Triple(R.string.attack, extraColors.gold, extraColors.onGold)
            Stat.HEALTH -> Triple(R.string.health, extraColors.health, extraColors.onHealth)
        }
    val description = stringResource(text, number)
    Box(
        Modifier
            .size(30.dp)
            .background(color, CircleShape)
            .clearAndSetSemantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        Text(
            number.toString(),
            color = onColor,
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
