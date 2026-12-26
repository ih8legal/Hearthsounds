package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.resources.*
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.StringResource
import org.jetbrains.compose.resources.painterResource
import org.jetbrains.compose.resources.pluralStringResource
import org.jetbrains.compose.resources.stringResource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import io.github.ih8legal.hearthsounds.data.ALL_CARDS
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSet
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.data.Names
import io.github.ih8legal.hearthsounds.data.SetGroup
import io.github.ih8legal.hearthsounds.data.Sort
import io.github.ih8legal.hearthsounds.data.TOP_COST

fun costLabel(cost: Int): String = if (cost == TOP_COST) "$cost+" else cost.toString()

@Composable
fun SheetHeading(text: String) {
    Text(
        text,
        Modifier.semantics { heading() },
        style = MaterialTheme.typography.titleMedium,
        fontWeight = FontWeight.SemiBold,
        color = extraColors.heading,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SetSheet(
    index: CardIndex,
    chosen: String,
    onDismiss: () -> Unit,
    onChoose: (String) -> Unit,
) {
    // The art of a set's most expensive legendary card stands for the set.
    val faces =
        remember(index) {
            index.cards
                .groupBy { it.set }
                .mapValues { (_, cards) ->
                    (cards.filter { it.rarity == "LEGENDARY" }.maxByOrNull { it.cost ?: 0 } ?: cards.first()).id
                }
        }
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(true)) {
        LazyColumn(
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(3.dp),
        ) {
            item {
                Text(
                    stringResource(Res.string.choose_a_set),
                    Modifier.padding(bottom = 9.dp).semantics { heading() },
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Medium,
                )
            }
            item {
                SetRow(stringResource(Res.string.all_cards), null, null, chosen == ALL_CARDS) { onChoose(ALL_CARDS) }
            }
            for ((group, title) in setGroups) {
                val sets = index.sets.filter { it.group == group }
                if (sets.isEmpty()) continue
                item {
                    Column(Modifier.padding(top = 14.dp, bottom = 7.dp)) { SheetHeading(stringResource(title)) }
                }
                items(sets, key = { it.id }) { set ->
                    SetRow(set.name, info(set), faces[set.id]?.let(index::artUrl), chosen == set.id) { onChoose(set.id) }
                }
            }
        }
    }
}

private val setGroups =
    listOf(
        SetGroup.STANDARD to Res.string.standard,
        SetGroup.WILD to Res.string.wild,
        SetGroup.HEROES to Res.string.heroes,
    )

@Composable
private fun info(set: CardSet) =
    if (set.year > 0) {
        stringResource(Res.string.set_info, set.year, set.count)
    } else {
        stringResource(Res.string.cards_count, set.count)
    }

@Composable
private fun SetRow(
    name: String,
    info: String?,
    art: String?,
    chosen: Boolean,
    onClick: () -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Surface(
        onClick = onClick,
        modifier = Modifier.semantics { selected = chosen },
        shape = RoundedCornerShape(14.dp),
        color = if (chosen) colors.secondaryContainer else extraColors.card,
        contentColor = if (chosen) colors.onSecondaryContainer else colors.onSurface,
    ) {
        Row(
            Modifier
                .fillMaxWidth()
                .heightIn(min = if (art == null) 56.dp else 76.dp)
                .padding(start = if (art == null) 18.dp else 8.dp, end = 16.dp, top = 8.dp, bottom = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(14.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (art != null) Art(art, Modifier.size(96.dp, 60.dp).clip(RoundedCornerShape(10.dp)), thumbnail = true)
            Column(Modifier.weight(1f)) {
                Text(name, style = MaterialTheme.typography.titleMedium)
                if (info != null) Text(info, style = MaterialTheme.typography.bodyMedium)
            }
            if (chosen) Icon(painterResource(Res.drawable.ic_check), null)
        }
    }
}

val Sort.label: StringResource
    get() =
        when (this) {
            Sort.MANA_UP -> Res.string.mana_up
            Sort.MANA_DOWN -> Res.string.mana_down
            Sort.NAME_UP -> Res.string.name_up
            Sort.NAME_DOWN -> Res.string.name_down
            Sort.ATTACK_UP -> Res.string.attack_up
            Sort.ATTACK_DOWN -> Res.string.attack_down
            Sort.HEALTH_UP -> Res.string.health_up
            Sort.HEALTH_DOWN -> Res.string.health_down
            Sort.NEWEST -> Res.string.newest
        }

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SortSheet(
    chosen: Sort,
    onDismiss: () -> Unit,
    onChoose: (Sort) -> Unit,
) {
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(true)) {
        Column(Modifier.verticalScroll(rememberScrollState()).padding(bottom = 16.dp).selectableGroup()) {
            Text(
                stringResource(Res.string.sort_by),
                Modifier.padding(horizontal = 24.dp, vertical = 8.dp).semantics { heading() },
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Medium,
            )
            for (sort in Sort.entries) {
                Row(
                    Modifier
                        .fillMaxWidth()
                        .selectable(sort == chosen, role = Role.RadioButton) { onChoose(sort) }
                        .heightIn(min = 52.dp)
                        .padding(horizontal = 24.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(stringResource(sort.label), Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
                    RadioButton(selected = sort == chosen, onClick = null)
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FilterSheet(
    filters: Filters,
    count: Int,
    onChange: (Filters) -> Unit,
    onDismiss: () -> Unit,
) {
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(true)) {
        Column(Modifier.padding(start = 16.dp, end = 16.dp, bottom = 16.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    stringResource(Res.string.filters),
                    Modifier.weight(1f).semantics { heading() },
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Medium,
                )
                TextButton(onClick = { onChange(Filters()) }, enabled = !filters.isEmpty) {
                    Text(stringResource(Res.string.clear_all))
                }
            }
            Column(
                Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Options(Res.string.filter_mana_cost, (0..TOP_COST).toList(), filters.costs, ::costLabel) {
                    onChange(filters.copy(costs = it))
                }
                Options(Res.string.filter_type, Names.types.keys, filters.types, { Names.of(Names.types, it) }) {
                    onChange(filters.copy(types = it))
                }
                Options(Res.string.filter_rarity, Names.rarities.keys, filters.rarities, { Names.of(Names.rarities, it) }) {
                    onChange(filters.copy(rarities = it))
                }
            }
            Button(
                onClick = onDismiss,
                modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
            ) {
                Text(
                    if (count == 1) stringResource(Res.string.show_one_card) else stringResource(Res.string.show_cards, formatNumber(count)),
                    style = MaterialTheme.typography.titleMedium,
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun <T> Options(
    title: StringResource,
    options: Collection<T>,
    chosen: Set<T>,
    label: (T) -> String,
    onChange: (Set<T>) -> Unit,
) {
    Column {
        SheetHeading(stringResource(title))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            for (option in options) {
                val on = option in chosen
                FilterChip(
                    selected = on,
                    onClick = { onChange(if (on) chosen - option else chosen + option) },
                    label = { Text(label(option)) },
                )
            }
        }
    }
}
