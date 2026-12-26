package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.resources.*
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.StringResource
import org.jetbrains.compose.resources.painterResource
import org.jetbrains.compose.resources.pluralStringResource
import org.jetbrains.compose.resources.stringResource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import io.github.ih8legal.hearthsounds.BuildConfig

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(
    cardsFrom: String?,
    details: Boolean,
    onDetails: (Boolean) -> Unit,
    opening: Opening,
    onOpening: (Opening) -> Unit,
    onBack: () -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(stringResource(Res.string.settings)) },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(painterResource(Res.drawable.ic_back), stringResource(Res.string.back)) }
                },
                colors =
                    TopAppBarDefaults.topAppBarColors(
                        containerColor = extraColors.bar,
                        titleContentColor = extraColors.onBar,
                        navigationIconContentColor = extraColors.onBar,
                    ),
            )
        },
    ) { inner ->
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(inner)
                .padding(20.dp)
                .widthIn(max = 640.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            SheetHeading(stringResource(Res.string.what_to_show))
            Surface(shape = RoundedCornerShape(24.dp), color = MaterialTheme.colorScheme.surfaceVariant) {
                Column(Modifier.selectableGroup().padding(8.dp)) {
                    DetailsChoice(false, chosen = !details, onDetails)
                    DetailsChoice(true, chosen = details, onDetails)
                }
            }
            Spacer(Modifier.height(4.dp))
            SheetHeading(stringResource(Res.string.opening_a_card))
            Surface(shape = RoundedCornerShape(24.dp), color = MaterialTheme.colorScheme.surfaceVariant) {
                Column(Modifier.padding(8.dp)) {
                    if (!details) {
                        Text(
                            stringResource(Res.string.only_whole_cards),
                            Modifier.padding(horizontal = 8.dp, vertical = 12.dp),
                            style = MaterialTheme.typography.bodyLarge,
                        )
                    }
                    SwitchRow(Res.string.slam_cards, Res.string.slam_cards_help, opening.slams, enabled = details) {
                        onOpening(opening.copy(slams = it))
                    }
                    SwitchRow(Res.string.play_entrance, Res.string.play_entrance_help, opening.sounds, enabled = details) {
                        onOpening(opening.copy(sounds = it))
                    }
                }
            }
            Spacer(Modifier.height(4.dp))
            SheetHeading(stringResource(Res.string.about))
            Text(stringResource(Res.string.about_unofficial), style = MaterialTheme.typography.bodyLarge)
            Text(stringResource(Res.string.about_content), style = MaterialTheme.typography.bodyLarge)
            Text(stringResource(Res.string.about_trademarks), style = MaterialTheme.typography.bodyLarge)
            Text(stringResource(Res.string.about_sources), style = MaterialTheme.typography.bodyLarge)
            Text(
                stringResource(Res.string.about_version, BuildConfig.VERSION_NAME, cardsFrom.orEmpty()),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

/** The choice from the first start, for those who changed their mind. */
@Composable
private fun DetailsChoice(
    details: Boolean,
    chosen: Boolean,
    onChoose: (Boolean) -> Unit,
) {
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .selectable(chosen, role = Role.RadioButton) { onChoose(details) }
            .padding(horizontal = 8.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        RadioButton(chosen, onClick = null)
        DetailsWords(details)
    }
}

@Composable
private fun SwitchRow(
    title: StringResource,
    help: StringResource,
    checked: Boolean,
    enabled: Boolean,
    onChange: (Boolean) -> Unit,
) {
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .toggleable(checked, enabled, Role.Switch, onValueChange = onChange)
            .alpha(if (enabled) 1f else 0.5f)
            .padding(horizontal = 8.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(16.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(stringResource(title), style = MaterialTheme.typography.titleLarge)
            Text(
                stringResource(help),
                style = MaterialTheme.typography.bodyLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Switch(checked, onCheckedChange = null, enabled = enabled)
    }
}

/** Goes below every list of cards and every card, so nobody takes the app for Blizzard's. */
@Composable
fun Notice(modifier: Modifier) {
    Text(
        stringResource(Res.string.notice),
        modifier.fillMaxWidth(),
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        textAlign = TextAlign.Center,
    )
}
