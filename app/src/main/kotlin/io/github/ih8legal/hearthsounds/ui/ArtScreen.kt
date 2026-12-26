package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.resources.*
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.StringResource
import org.jetbrains.compose.resources.painterResource
import org.jetbrains.compose.resources.pluralStringResource
import org.jetbrains.compose.resources.stringResource
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.geometry.isSpecified
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.toSize
import androidx.core.view.WindowCompat
import coil3.compose.AsyncImage
import io.github.ih8legal.hearthsounds.art.artRequest
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex

private const val MOST_ZOOM = 5f
private const val TAP_ZOOM = 2.5f

/** The card or its art on its own. Pinch or double-tap to zoom, drag to look around. */
@Composable
fun ArtScreen(
    index: CardIndex,
    card: Card,
    view: CardView,
    onBack: () -> Unit,
) {
    LightButtonsWhileShown()
    val moving = movingArt(card, view, index)
    var zoomed by remember { mutableStateOf(ArtView()) }
    var art by remember { mutableStateOf(Size.Unspecified) }

    fun move(
        area: IntSize,
        focus: Offset,
        pan: Offset,
        zoom: Float,
    ) {
        if (art.isSpecified && !art.isEmpty()) zoomed = zoomed.moved(area.toSize(), art, focus, pan, zoom)
    }

    val zoomable =
        Modifier
            .fillMaxSize()
            .pointerInput(card.id) {
                detectTransformGestures { focus, pan, change, _ ->
                    move(size, focus, pan, (zoomed.zoom * change).coerceIn(1f, MOST_ZOOM))
                }
            }.pointerInput(card.id) {
                detectTapGestures(onDoubleTap = { move(size, it, Offset.Zero, if (zoomed.zoom > 1f) 1f else TAP_ZOOM) })
            }.graphicsLayer {
                scaleX = zoomed.zoom
                scaleY = zoomed.zoom
                translationX = zoomed.offset.x
                translationY = zoomed.offset.y
            }

    Box(Modifier.fillMaxSize().background(Color.Black), contentAlignment = Alignment.Center) {
        val shown = moving?.shown
        if (shown != null) SideEffect { art = shown.size }
        if (shown is MovingPicture) {
            Image(shown.painter, card.name, zoomable, contentScale = ContentScale.Fit)
        } else if (view.isWhole) {
            // The normal version stays until the other one is there.
            if (shown == null) WholeCardImage(card, index, zoomable, large = true, asHero = view == CardView.HERO, onSize = { art = it })
            moving?.scene?.let {
                // The gestures belong to the whole screen, and not only to the card.
                Box(zoomable, contentAlignment = Alignment.Center) { DiamondCard(it, card.name, Modifier.aspectRatio(CardBox.RATIO)) }
            }
        } else {
            AsyncImage(
                model = artRequest(LocalContext.current, index.artUrl(card.id)),
                contentDescription = card.name,
                modifier = zoomable,
                onSuccess = { art = it.painter.intrinsicSize },
                contentScale = ContentScale.Fit,
            )
        }
        if (moving != null) MovingArtStatus(moving, Modifier.align(Alignment.Center))
        RoundButton(
            Res.drawable.ic_close,
            stringResource(Res.string.close),
            onBack,
            Modifier.align(Alignment.TopStart).safeDrawingPadding().padding(8.dp),
        )
    }
}

/** The background is black here, so the phone's navigation buttons have to be light. */
@Composable
private fun LightButtonsWhileShown() {
    val window = LocalActivity.current?.window ?: return
    DisposableEffect(window) {
        val bars = WindowCompat.getInsetsController(window, window.decorView)
        val before = bars.isAppearanceLightNavigationBars
        bars.isAppearanceLightNavigationBars = false
        onDispose { bars.isAppearanceLightNavigationBars = before }
    }
}
