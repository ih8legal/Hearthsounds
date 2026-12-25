package io.github.ih8legal.hearthsounds.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import io.github.ih8legal.hearthsounds.BuildConfig
import io.github.ih8legal.hearthsounds.R

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AboutScreen(
    cardsFrom: String?,
    details: Boolean,
    onDetails: (Boolean) -> Unit,
    onBack: () -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(stringResource(R.string.about)) },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(painterResource(R.drawable.ic_back), stringResource(R.string.back)) }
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
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                SheetHeading(stringResource(R.string.shown_with_cards))
                Column(Modifier.selectableGroup()) {
                    DetailsChoice(false, chosen = !details, onDetails)
                    DetailsChoice(true, chosen = details, onDetails)
                }
            }
            Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineMedium)
            Text(stringResource(R.string.about_unofficial), style = MaterialTheme.typography.bodyLarge)
            Text(stringResource(R.string.about_content), style = MaterialTheme.typography.bodyLarge)
            Text(stringResource(R.string.about_trademarks), style = MaterialTheme.typography.bodyLarge)
            Text(stringResource(R.string.about_sources), style = MaterialTheme.typography.bodyLarge)
            Text(
                stringResource(R.string.about_version, BuildConfig.VERSION_NAME, cardsFrom.orEmpty()),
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
            .clip(RoundedCornerShape(12.dp))
            .selectable(chosen, role = Role.RadioButton) { onChoose(details) }
            .padding(vertical = 10.dp),
        horizontalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        RadioButton(chosen, onClick = null)
        DetailsWords(details)
    }
}

/** Goes below every list of cards and every card, so nobody takes the app for Blizzard's. */
@Composable
fun Notice(modifier: Modifier) {
    Text(
        stringResource(R.string.notice),
        modifier.fillMaxWidth(),
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        textAlign = TextAlign.Center,
    )
}
