package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.resources.*
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.StringResource
import org.jetbrains.compose.resources.painterResource
import org.jetbrains.compose.resources.pluralStringResource
import org.jetbrains.compose.resources.stringResource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import io.github.ih8legal.hearthsounds.art.canDrawLooks
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.Stat

/** Onyxia. She has every number a minion can have, a short name, and a picture without bars. */
private const val EXAMPLE = "EX1_562"

/** Asks once how much to show of each card. The settings have the same choice. */
@Composable
fun WelcomeScreen(
    index: CardIndex?,
    onChoose: (Boolean) -> Unit,
) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        Surface(color = extraColors.bar, contentColor = extraColors.onBar) {
            Column(
                Modifier
                    .fillMaxWidth()
                    .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal))
                    .padding(start = 20.dp, end = 20.dp, top = 28.dp, bottom = 24.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Text(stringResource(Res.string.app_name), style = MaterialTheme.typography.titleMedium)
                Text(
                    stringResource(Res.string.what_to_show),
                    Modifier.semantics { heading() },
                    style = MaterialTheme.typography.headlineMedium,
                    fontWeight = FontWeight.Medium,
                )
            }
        }
        Column(
            Modifier
                .align(Alignment.CenterHorizontally)
                .widthIn(max = 560.dp)
                .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal))
                .navigationBarsPadding()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Option(index, details = false, onChoose)
            Option(index, details = true, onChoose)
            Text(stringResource(Res.string.change_later), style = MaterialTheme.typography.bodyLarge)
            Notice(Modifier.padding(top = 10.dp))
        }
    }
}

@Composable
private fun Option(
    index: CardIndex?,
    details: Boolean,
    onChoose: (Boolean) -> Unit,
) {
    Surface(
        onClick = { onChoose(details) },
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(24.dp),
        color = MaterialTheme.colorScheme.surfaceVariant,
    ) {
        Row(
            Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            // What the library looks like with this choice.
            Box(Modifier.width(136.dp).clearAndSetSemantics {}) {
                val card = index?.card(EXAMPLE)
                when {
                    card == null -> {}
                    details -> WholeCardTile(card, index, onClick = {}, enabled = false)
                    else -> CardTile(card, index.artUrl(card.id), Stat.MANA, onClick = {}, enabled = false)
                }
            }
            DetailsWords(details, Modifier.weight(1f))
        }
    }
}

/** Says what a card comes with, for the choice between art only and all the details. */
@Composable
fun DetailsWords(
    details: Boolean,
    modifier: Modifier = Modifier,
) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(
            stringResource(if (details) Res.string.all_details else Res.string.art_only),
            style = MaterialTheme.typography.titleLarge,
        )
        Text(
            stringResource(
                when {
                    !details -> Res.string.art_only_help
                    canDrawLooks -> Res.string.all_details_help
                    else -> Res.string.all_details_help_still
                },
            ),
            style = MaterialTheme.typography.bodyLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}
