package io.github.ih8legal.hearthsounds.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.BiasAlignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.R
import io.github.ih8legal.hearthsounds.art.artRequest
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.Names
import io.github.ih8legal.hearthsounds.share.SharedSound

/** Cards with more sounds than this, mostly heroes, get smaller rows. */
private const val FEW_SOUNDS = 6
private val widest = 640.dp

@Composable
fun CardScreen(
    index: CardIndex,
    card: Card,
    onArt: () -> Unit,
    onBack: () -> Unit,
) {
    val app = LocalContext.current.applicationContext as App
    var sharing by remember { mutableStateOf<SharedSound?>(null) }
    DisposableEffect(card.id) { onDispose { app.player.stop() } }

    Box(
        Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal)),
        contentAlignment = Alignment.TopCenter,
    ) {
        val bottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
        LazyColumn(
            Modifier.widthIn(max = widest).fillMaxSize(),
            contentPadding = PaddingValues(bottom = bottom + 24.dp),
        ) {
            item(contentType = "art") { CardArt(index.artUrl(card.id), onArt) }
            item(contentType = "title") { Title(card) }
            if (card.sounds.isEmpty()) {
                item(contentType = "heading") { Heading(stringResource(R.string.sounds)) }
                item(contentType = "note") {
                    Text(
                        stringResource(R.string.no_sounds),
                        Modifier.padding(horizontal = 20.dp),
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            for ((group, sounds) in card.sounds.groupBy { it.group }.toSortedMap()) {
                item(contentType = "heading") {
                    Heading(index.groups.getOrNull(group) ?: stringResource(R.string.sounds))
                }
                itemsIndexed(sounds, contentType = { _, _ -> "sound" }) { i, sound ->
                    SoundRow(
                        // With the files' names, because a newer list can put another sound in this row.
                        key = "${card.id} $group $i ${sound.files.joinToString()}",
                        sound = sound,
                        index = index,
                        small = card.sounds.size > FEW_SOUNDS,
                        shape = rowShape(first = i == 0, last = i == sounds.lastIndex),
                        onShare = {
                            sharing =
                                SharedSound(card.name, sound.label, index.artUrl(card.id), it) {
                                    app.sounds.load(sound, index).getOrThrow()
                                }
                        },
                    )
                }
            }
            item(contentType = "heading") { Heading(stringResource(R.string.about_this_card)) }
            item(contentType = "facts") { Facts(index, card) }
            item(contentType = "notice") { Notice(Modifier.padding(start = 20.dp, end = 20.dp, top = 24.dp)) }
        }
        RoundButton(
            R.drawable.ic_back,
            stringResource(R.string.back),
            onBack,
            Modifier
                .align(Alignment.TopStart)
                .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top))
                .padding(8.dp),
        )
    }

    sharing?.let { ShareSheet(it, onDismiss = { sharing = null }) }
}

private fun rowShape(
    first: Boolean,
    last: Boolean,
): RoundedCornerShape {
    val top = if (first) 20.dp else 6.dp
    val bottom = if (last) 20.dp else 6.dp
    return RoundedCornerShape(top, top, bottom, bottom)
}

@Composable
private fun CardArt(
    url: String,
    onClick: () -> Unit,
) {
    Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(bottomStart = 28.dp, bottomEnd = 28.dp))) {
        AsyncImage(
            model = artRequest(LocalContext.current, url),
            contentDescription = null,
            modifier =
                Modifier
                    .testTag("art")
                    .fillMaxWidth()
                    .aspectRatio(1.08f)
                    .background(MaterialTheme.colorScheme.surfaceVariant)
                    .clickable(onClickLabel = stringResource(R.string.view_art), onClick = onClick),
            contentScale = ContentScale.Crop,
            alignment = BiasAlignment(0f, -0.4f),
        )
        // Keeps the clock and battery readable over light art.
        Box(
            Modifier
                .fillMaxWidth()
                .height(80.dp)
                .background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = 0.55f), Color.Transparent))),
        )
    }
}

@Composable
private fun Title(card: Card) {
    Column(
        Modifier.padding(start = 20.dp, end = 20.dp, top = 20.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Text(
            card.name,
            Modifier.semantics { heading() },
            style = MaterialTheme.typography.headlineLarge,
            fontWeight = FontWeight.Medium,
        )
        if (!card.flavor.isNullOrBlank()) {
            Text(
                card.flavor,
                style = MaterialTheme.typography.bodyLarge,
                fontStyle = FontStyle.Italic,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun Heading(text: String) {
    Text(
        text,
        Modifier.padding(start = 20.dp, end = 20.dp, top = 22.dp, bottom = 10.dp).semantics { heading() },
        style = MaterialTheme.typography.titleMedium,
        fontWeight = FontWeight.SemiBold,
        color = extraColors.heading,
    )
}

@Composable
private fun Facts(
    index: CardIndex,
    card: Card,
) {
    val type = Names.of(Names.types, card.type)
    val facts =
        listOf(
            R.string.card_class to card.classes.joinToString { Names.of(Names.classes, it) },
            R.string.card_type to if (card.cost == null) type else stringResource(R.string.type_and_mana, type, card.cost),
            R.string.card_rarity to card.rarity.takeIf(String::isNotBlank)?.let { Names.of(Names.rarities, it) },
            R.string.card_set to index.set(card.set)?.name,
            R.string.card_artist to card.artist,
        )
    Column(Modifier.padding(horizontal = 20.dp)) {
        for ((name, value) in facts) {
            if (value.isNullOrBlank()) continue
            Row(Modifier.heightIn(min = 38.dp).semantics(mergeDescendants = true) {}) {
                Text(
                    stringResource(name),
                    Modifier.widthIn(min = 92.dp),
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(value, style = MaterialTheme.typography.bodyLarge)
            }
        }
    }
}
