package io.github.ih8legal.hearthsounds.ui

import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.core.view.WindowCompat
import coil3.compose.AsyncImage
import io.github.ih8legal.hearthsounds.R
import io.github.ih8legal.hearthsounds.art.artRequest

private const val MOST_ZOOM = 5f
private const val TAP_ZOOM = 2.5f

/** The art on its own. Pinch or double-tap to zoom, drag to look around. */
@Composable
fun ArtScreen(
    url: String,
    cardName: String,
    onBack: () -> Unit,
) {
    LightButtonsWhileShown()
    var zoom by remember { mutableFloatStateOf(1f) }
    var offset by remember { mutableStateOf(Offset.Zero) }

    /** Zooms around [focus] and keeps the picture from being dragged away. */
    fun move(
        area: IntSize,
        focus: Offset,
        pan: Offset,
        newZoom: Float,
    ) {
        val fromCenter = focus - Offset(area.width / 2f, area.height / 2f)
        val moved = fromCenter - (fromCenter - offset) * (newZoom / zoom) + pan
        val farX = area.width * (newZoom - 1) / 2
        val farY = area.height * (newZoom - 1) / 2
        zoom = newZoom
        offset = Offset(moved.x.coerceIn(-farX, farX), moved.y.coerceIn(-farY, farY))
    }

    Box(Modifier.fillMaxSize().background(Color.Black)) {
        AsyncImage(
            model = artRequest(LocalContext.current, url),
            contentDescription = cardName,
            modifier =
                Modifier
                    .fillMaxSize()
                    .pointerInput(url) {
                        detectTransformGestures { focus, pan, change, _ ->
                            move(size, focus, pan, (zoom * change).coerceIn(1f, MOST_ZOOM))
                        }
                    }.pointerInput(url) {
                        detectTapGestures(onDoubleTap = { move(size, it, Offset.Zero, if (zoom > 1f) 1f else TAP_ZOOM) })
                    }.graphicsLayer {
                        scaleX = zoom
                        scaleY = zoom
                        translationX = offset.x
                        translationY = offset.y
                    },
            contentScale = ContentScale.Fit,
        )
        RoundButton(
            R.drawable.ic_close,
            stringResource(R.string.close),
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
