package io.github.ih8legal.hearthsounds.ui

import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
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
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.windowInsetsTopHeight
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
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
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.R
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.art.artRequest
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.Names
import io.github.ih8legal.hearthsounds.share.SharedSound

/** Cards with more sounds than this, mostly heroes, get smaller rows. */
private const val FEW_SOUNDS = 6
private val widest = 640.dp

/** The art is cropped to a little wider than it is high. Signature art is a tall picture, so it gets more height. */
private const val WIDE = 1.08f
private const val TALL = 0.8f

/** Faces are mostly in the upper half of the art. */
private val upperHalf = BiasAlignment(0f, -0.4f)

@Composable
fun CardScreen(
    index: CardIndex,
    card: Card,
    details: Boolean,
    onArt: (ArtVersion) -> Unit,
    onBack: () -> Unit,
) {
    val app = LocalContext.current.applicationContext as App
    val versions = if (details) card.shownVersions() else listOf(ArtVersion.NORMAL)
    var chosen by rememberSaveable(card.id) { mutableStateOf(ArtVersion.NORMAL) }
    val version = chosen.takeIf(versions::contains) ?: ArtVersion.NORMAL // A newer list can have fewer versions.
    var sharing by remember { mutableStateOf<SharedSound?>(null) }
    DisposableEffect(card.id) { onDispose { app.player.stop() } }

    Box(
        Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal)),
        contentAlignment = Alignment.TopCenter,
    ) {
        val bottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
        val scroll = rememberLazyListState()
        LazyColumn(
            Modifier.widthIn(max = widest).fillMaxSize(),
            state = scroll,
            contentPadding = PaddingValues(bottom = bottom + 24.dp),
        ) {
            item(contentType = "art") { CardArt(index, card, version, onClick = { onArt(version) }) }
            if (versions.size > 1) {
                item(contentType = "versions") { Versions(versions, version, onChoose = { chosen = it }) }
            }
            item(contentType = "title") { Title(card, details) }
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
            item(contentType = "facts") { Facts(index, card, details) }
            item(contentType = "notice") { Notice(Modifier.padding(start = 20.dp, end = 20.dp, top = 24.dp)) }
        }
        ClockShade(scroll)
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

/** Keeps the clock and battery readable, over light art and over the text when the art is out of view. */
@Composable
private fun ClockShade(scroll: LazyListState) {
    val artIsGone by remember(scroll) { derivedStateOf { scroll.firstVisibleItemIndex > 0 } }
    if (artIsGone) {
        Box(Modifier.fillMaxWidth().windowInsetsTopHeight(WindowInsets.statusBars).background(extraColors.bar))
    } else {
        Box(
            Modifier
                .widthIn(max = widest)
                .fillMaxWidth()
                .height(80.dp)
                .background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = 0.55f), Color.Transparent))),
        )
    }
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
    index: CardIndex,
    card: Card,
    version: ArtVersion,
    onClick: () -> Unit,
) {
    val moving = movingArt(card, version, index)
    val proportions by animateFloatAsState(if (version == ArtVersion.SIGNATURE && moving?.loading == false) TALL else WIDE)
    Box(
        Modifier
            .testTag("art")
            .fillMaxWidth()
            .aspectRatio(proportions)
            .clip(RoundedCornerShape(bottomStart = 28.dp, bottomEnd = 28.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .clickable(onClickLabel = stringResource(R.string.view_art), onClick = onClick),
    ) {
        // The normal art stays until the other version is there.
        AsyncImage(
            model = artRequest(LocalContext.current, index.artUrl(card.id)),
            contentDescription = null,
            modifier = Modifier.fillMaxSize(),
            contentScale = ContentScale.Crop,
            alignment = upperHalf,
        )
        Crossfade(moving?.painter) { painter ->
            if (painter != null) {
                Image(
                    painter,
                    contentDescription = null,
                    modifier = Modifier.testTag("moving art").fillMaxSize(),
                    contentScale = ContentScale.Crop,
                    alignment = upperHalf,
                )
            }
        }
        if (moving != null) MovingArtStatus(moving, Modifier.align(Alignment.Center))
    }
}

/** Switches between the versions of the art. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Versions(
    versions: List<ArtVersion>,
    chosen: ArtVersion,
    onChoose: (ArtVersion) -> Unit,
) {
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth().padding(start = 20.dp, end = 20.dp, top = 16.dp)) {
        versions.forEachIndexed { i, version ->
            SegmentedButton(
                selected = version == chosen,
                onClick = { onChoose(version) },
                shape = SegmentedButtonDefaults.itemShape(i, versions.size),
            ) {
                Text(stringResource(version.label), maxLines = 1)
            }
        }
    }
}

@Composable
private fun Title(
    card: Card,
    details: Boolean,
) {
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
        if (details) {
            Numbers(listOfNotNull(card.mana(), card.strength(), card.endurance()))
            if (card.text != null) {
                Text(cardText(card.text), Modifier.padding(bottom = 6.dp), style = MaterialTheme.typography.bodyLarge)
            }
        }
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

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Numbers(numbers: List<Pair<NumberKind, Int>>) {
    if (numbers.isEmpty()) return
    FlowRow(
        Modifier.padding(vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(20.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        for (number in numbers) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                NumberBadge(number, size = 36.dp)
                // The badge already says what it is to a screen reader.
                Text(
                    stringResource(number.first.label),
                    Modifier.clearAndSetSemantics {},
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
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
    details: Boolean,
) {
    val type = Names.of(Names.types, card.type)
    val kinds = card.kinds.joinToString { Names.of(Names.kinds, it) }
    val facts =
        listOf(
            R.string.card_class to card.classes.joinToString { Names.of(Names.classes, it) },
            // With all the details, the mana is already below the card's name.
            R.string.card_type to
                if (card.cost == null || details) type else stringResource(R.string.type_and_mana, type, card.cost),
            (if (card.type == "SPELL") R.string.card_school else R.string.card_minion_type) to kinds.takeIf { details },
            R.string.card_runes to card.runes.takeIf { details },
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
                    Modifier.widthIn(min = if (details) 112.dp else 92.dp),
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(value, style = MaterialTheme.typography.bodyLarge)
            }
        }
    }
}
