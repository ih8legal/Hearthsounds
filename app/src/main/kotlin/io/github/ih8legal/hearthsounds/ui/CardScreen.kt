package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.resources.*
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.StringResource
import org.jetbrains.compose.resources.painterResource
import org.jetbrains.compose.resources.pluralStringResource
import org.jetbrains.compose.resources.stringResource
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.Crossfade
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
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
import androidx.compose.foundation.layout.fillMaxHeight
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
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.PagerState
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.BiasAlignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.boundsInParent
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.onPlaced
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.compose.ui.util.lerp
import coil3.compose.AsyncImage
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.art.artRequest
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.cards.isSkin
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound
import io.github.ih8legal.hearthsounds.data.Names
import io.github.ih8legal.hearthsounds.share.SharedSound
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.math.ceil
import kotlin.math.roundToInt

/** Cards with more sounds than this, mostly heroes, get smaller rows. */
private const val FEW_SOUNDS = 6
private val widest = 640.dp

/** The art is cropped to a little wider than it is high. Signature art is a tall picture, so it gets more height. */
private const val WIDE = 1.08f
private const val TALL = 0.8f

/** A whole card doesn't use the full width, so that the page still starts on the screen. */
private const val WHOLE = 0.87f

/** A sound that starts later than this after a landing seems to have nothing to do with it. */
private const val LATE_MS = 500L

private val pictureShape = RoundedCornerShape(bottomStart = 28.dp, bottomEnd = 28.dp)

/** Faces are mostly in the upper half of the art. */
private val upperHalf = BiasAlignment(0f, -0.4f)

/**
 * Everything about a card.
 *
 * @param arrival if the card was just picked in the library
 * @param hasEntrance if its entrance can be heard then
 */
@Composable
fun CardScreen(
    index: CardIndex,
    card: Card,
    details: Boolean,
    arrival: Arrival?,
    hasEntrance: Boolean,
    onPicture: (CardView) -> Unit,
    onBack: () -> Unit,
) {
    val app = LocalContext.current.applicationContext as App
    val views = card.views(details)
    val pager = rememberPagerState { views.size }
    val scope = rememberCoroutineScope()
    var sharing by remember { mutableStateOf<SharedSound?>(null) }
    DisposableEffect(card.id) { onDispose { app.player.stop() } }
    if (arrival != null) {
        LaunchedEffect(arrival) { arrival.land(app, index) }
        if (hasEntrance) LaunchedEffect(arrival) { app.playEntrance(arrival, index) }
    }

    Box(
        Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal)),
        contentAlignment = Alignment.TopCenter,
    ) {
        val bottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
        val scroll = rememberLazyListState()
        LazyColumn(
            Modifier.widthIn(max = widest).fillMaxSize().graphicsLayer {
                val shake = arrival?.shake ?: Offset.Zero
                translationX = shake.x.dp.toPx()
                translationY = shake.y.dp.toPx()
                // It comes a bit closer, so that nothing can be seen next to it.
                scaleX = 1 + 2 * (arrival?.quake ?: 0f).dp.toPx() / size.width
                scaleY = scaleX
                transformOrigin = TransformOrigin(0.5f, size.width / WHOLE / 2 / size.height)
            },
            state = scroll,
            contentPadding = PaddingValues(bottom = bottom + 24.dp),
        ) {
            item(contentType = "picture") { Pictures(index, card, views, pager, arrival, onPicture) }
            if (views.size > 1) {
                item(contentType = "views") {
                    Views(views, pager.targetPage, onChoose = { scope.launch { pager.animateScrollToPage(it) } })
                }
            }
            item(contentType = "title") { Title(card, details) }
            if (card.sounds.isEmpty()) {
                item(contentType = "heading") { Heading(stringResource(Res.string.sounds)) }
                item(contentType = "note") {
                    Text(
                        stringResource(Res.string.no_sounds),
                        Modifier.padding(horizontal = 20.dp),
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            for ((group, sounds) in card.sounds.groupBy { it.group }.toSortedMap()) {
                item(contentType = "heading") {
                    Heading(index.groups.getOrNull(group) ?: stringResource(Res.string.sounds))
                }
                itemsIndexed(sounds, contentType = { _, _ -> "sound" }) { i, sound ->
                    SoundRow(
                        key = card.keyOf(sound),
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
            item(contentType = "heading") { Heading(stringResource(Res.string.about_this_card)) }
            item(contentType = "facts") { Facts(index, card, details) }
            item(contentType = "notice") { Notice(Modifier.padding(start = 20.dp, end = 20.dp, top = 24.dp)) }
        }
        ClockShade(scroll)
        RoundButton(
            Res.drawable.ic_back,
            stringResource(Res.string.back),
            onBack,
            Modifier
                .align(Alignment.TopStart)
                .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top))
                .padding(8.dp),
        )
    }

    sharing?.let { ShareSheet(it, onDismiss = { sharing = null }) }
}

/** With the files' names, because a newer list can put another sound in the same row. */
private fun Card.keyOf(sound: CardSound) = "$id ${sound.group} ${sound.label} ${sound.files.joinToString()}"

/** Plays what the game plays when a card comes into play, as soon as the card has landed. The card waits a bit for that. */
private suspend fun App.playEntrance(
    arrival: Arrival,
    index: CardIndex,
) = coroutineScope {
    val sound = arrival.card.entrance
    val key = sound?.let(arrival.card::keyOf)
    arrival.landing?.let { launch { thuds.prepare(it, index) } }
    val loading = async { if (sound == null || key == null) null else sounds.load(sound, index).getOrNull()?.also { player.prepare(key, it) } }
    launch {
        loading.join()
        arrival.mayLand = true
    }
    snapshotFlow { arrival.hasLanded }.first { it }
    arrival.landing?.let { thuds.play(it, index) }
    if (key == null) return@coroutineScope
    player.want(key)
    // Without a landing it can come at any time.
    val loaded = if (arrival.landing == null) loading.await() else withTimeoutOrNull(LATE_MS) { loading.await() }
    when {
        player.waiting.value != key -> Unit // Its row was faster, or the person has picked another one.
        loaded == null -> player.forget(key)
        else -> player.toggle(key, loaded)
    }
}

/** Keeps the clock and battery readable, over the picture and over the rest of the page. */
@Composable
private fun ClockShade(scroll: LazyListState) {
    val pictureIsGone by remember(scroll) { derivedStateOf { scroll.firstVisibleItemIndex > 0 } }
    if (pictureIsGone) {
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

/** The top of the page. There is one picture for each way to look at the card, and a swipe goes to the next one. */
@Composable
private fun Pictures(
    index: CardIndex,
    card: Card,
    views: List<CardView>,
    pager: PagerState,
    arrival: Arrival?,
    onClick: (CardView) -> Unit,
) {
    Box(Modifier.testTag("picture").fillMaxWidth().fitting(views, pager).clip(pictureShape)) {
        // The cards change, but the board stays.
        if (views.any(CardView::isWhole)) Board(card, index, Modifier.asHighAsForACard())
        HorizontalPager(pager, Modifier.fillMaxSize(), key = views::get, userScrollEnabled = arrival?.hasLanded != false) { page ->
            val view = views[page]
            // The next one is made ahead of time, but it shouldn't load something that nobody may want to see.
            val isShown by remember(pager, page) { derivedStateOf { pager.layoutInfo.visiblePagesInfo.any { it.index == page } } }
            val moving = if (isShown) movingArt(card, view, index) else null
            if (view.isWhole) {
                CardItself(index, card, moving, asHero = view == CardView.HERO, arrival.takeIf { page == 0 }) { onClick(view) }
            } else {
                CardArt(index, card, moving) { onClick(view) }
            }
        }
    }
}

/** How wide the picture is for its height. */
private val CardView.proportions: Float
    get() =
        when {
            isWhole -> WHOLE
            version == ArtVersion.SIGNATURE -> TALL
            else -> WIDE
        }

/** What has to do with whole cards keeps its size while there is less room for it, on the way to or from only the art. */
private fun Modifier.asHighAsForACard(): Modifier = wrapContentHeight(Alignment.Top, unbounded = true).fillMaxWidth().aspectRatio(WHOLE)

/** Makes it as high as the picture that is shown needs it. On the way to the next one it gets there step by step. */
private fun Modifier.fitting(
    views: List<CardView>,
    pager: PagerState,
): Modifier =
    layout { content, room ->
        val place = (pager.currentPage + pager.currentPageOffsetFraction).coerceIn(0f, views.lastIndex.toFloat())
        val (before, after) = views[place.toInt()] to views[ceil(place).toInt()]
        val height = (room.maxWidth / lerp(before.proportions, after.proportions, place % 1)).roundToInt()
        val placed = content.measure(Constraints.fixed(room.maxWidth, height))
        layout(placed.width, placed.height) { placed.place(0, 0) }
    }

@Composable
private fun CardItself(
    index: CardIndex,
    card: Card,
    moving: MovingArt?,
    asHero: Boolean,
    arrival: Arrival?,
    onClick: () -> Unit,
) {
    Box(Modifier.asHighAsForACard(), contentAlignment = Alignment.Center) {
        Box(
            Modifier
                .windowInsetsPadding(WindowInsets.statusBars)
                .padding(top = 8.dp, bottom = 6.dp)
                .fillMaxHeight()
                .aspectRatio(CardBox.RATIO, matchHeightConstraintsFirst = true)
                .landingPlace(arrival, isPortrait = asHero || card.isSkin)
                .clip(RoundedCornerShape(24.dp))
                .clickable(onClickLabel = stringResource(Res.string.view_card), onClick = onClick),
        ) {
            // The normal card stays until the other one is there.
            Crossfade(moving?.shown) { shown ->
                when (shown) {
                    null -> WholeCardImage(card, index, Modifier.fillMaxSize(), large = true, asHero = asHero)
                    is MovingPicture -> Image(shown.painter, card.name, Modifier.testTag("moving art").fillMaxSize())
                    is MovingScene -> Unit
                }
            }
            // It comes by itself when it is ready.
            AnimatedContent(moving?.scene, Modifier.fillMaxSize(), { EnterTransition.None togetherWith fadeOut() }) { scene ->
                if (scene != null) DiamondCard(scene, card.name, Modifier.fillMaxSize())
            }
            if (moving != null) MovingArtStatus(moving, Modifier.align(Alignment.Center))
        }
    }
}

@Composable
private fun CardArt(
    index: CardIndex,
    card: Card,
    moving: MovingArt?,
    onClick: () -> Unit,
) {
    Box(
        Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .clickable(onClickLabel = stringResource(Res.string.view_art), onClick = onClick),
    ) {
        // The normal art stays until the other version is there.
        AsyncImage(
            model = artRequest(LocalContext.current, index.artUrl(card.id)),
            contentDescription = null,
            modifier = Modifier.fillMaxSize(),
            contentScale = ContentScale.Crop,
            alignment = upperHalf,
        )
        Crossfade(moving?.shown as? MovingPicture) { shown ->
            if (shown != null) {
                Image(
                    shown.painter,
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

/** Switches between the ways to look at the card. There can be more of them than fit next to each other. */
@Composable
private fun Views(
    views: List<CardView>,
    chosen: Int,
    onChoose: (Int) -> Unit,
) {
    val scroll = rememberScrollState()
    val side = with(LocalDensity.current) { 20.dp.toPx() }
    val middles = remember { FloatArray(CardView.entries.size) }
    // After a swipe on the picture, its button may still be next to the screen.
    LaunchedEffect(chosen) { scroll.animateScrollTo((side + middles[chosen] - scroll.viewportSize / 2f).roundToInt()) }
    Row(
        Modifier
            .fillMaxWidth()
            .horizontalScroll(scroll)
            .padding(start = 20.dp, end = 20.dp, top = 12.dp)
            .selectableGroup(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        views.forEachIndexed { i, view ->
            FilterChip(
                selected = i == chosen,
                onClick = { onChoose(i) },
                label = { Text(stringResource(view.label), maxLines = 1) },
                modifier = Modifier.onPlaced { middles[i] = it.boundsInParent().center.x },
            )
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
            card.plainText?.let {
                Text(cardText(it), Modifier.padding(bottom = 6.dp), style = MaterialTheme.typography.bodyLarge)
            }
        }
        val flavor = card.flavor
        if (!flavor.isNullOrBlank()) {
            Text(
                flavor,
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
            Res.string.card_class to card.classes.joinToString { Names.of(Names.classes, it) },
            // With all the details, the mana is already below the card's name.
            Res.string.card_type to
                card.cost.let { if (it == null || details) type else stringResource(Res.string.type_and_mana, type, it) },
            (if (card.type == "SPELL") Res.string.card_school else Res.string.card_minion_type) to kinds.takeIf { details },
            Res.string.card_runes to card.runes.takeIf { details },
            Res.string.card_rarity to card.rarity.takeIf(String::isNotBlank)?.let { Names.of(Names.rarities, it) },
            Res.string.card_set to index.set(card.set)?.name,
            Res.string.card_artist to card.artist,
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
