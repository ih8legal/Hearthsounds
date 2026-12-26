package io.github.ih8legal.hearthsounds.ui

import androidx.compose.animation.Crossfade
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex

/** What most of the game's boards look like from far away. */
private val GROUND = Color(0xFFB98B4A)

/** The game puts more light on some parts of its boards than on others. This is close to that, without its lamps. */
private val LAMPS =
    ColorMatrix().apply {
        setToSaturation(1.12f)
        for (color in 0..2) {
            for (from in 0..2) this[color, from] *= 1.06f
            this[color, 4] = -21f
        }
    }

private val EDGE = Color(0xFF140800)

/** A card doesn't lie in the middle, because there is room for the clock above it. */
private const val MIDDLE = 0.53f

/** Puts something on the board of the game that came with a card's set. It looks the same by day and by night. */
@Composable
fun Board(
    card: Card,
    index: CardIndex,
    modifier: Modifier,
    content: @Composable BoxScope.() -> Unit,
) {
    val app = LocalContext.current.applicationContext as App
    var ground by remember { mutableStateOf<ImageBitmap?>(null) }
    LaunchedEffect(card.set, index) { runCatching { app.landings.board(card.set, index) }.onSuccess { ground = it.asImageBitmap() } }
    Box(modifier.background(GROUND)) {
        Crossfade(ground, Modifier.matchParentSize()) { picture ->
            if (picture != null) {
                Image(
                    picture,
                    contentDescription = null,
                    Modifier.fillMaxSize(),
                    contentScale = ContentScale.Crop,
                    colorFilter = ColorFilter.colorMatrix(LAMPS),
                    filterQuality = FilterQuality.High,
                )
            }
        }
        Box(Modifier.matchParentSize().shadedEdges())
        content()
    }
}

private fun Modifier.shadedEdges(): Modifier =
    drawWithCache {
        val around =
            Brush.radialGradient(
                0.23f to Color.Transparent,
                0.65f to EDGE.copy(alpha = 0.1f),
                1f to EDGE.copy(alpha = 0.62f),
                center = Offset(size.width / 2, size.height * MIDDLE),
                radius = size.width * 0.95f,
            )
        val below = Brush.verticalGradient(listOf(Color.Transparent, Color.Black.copy(alpha = 0.45f)), size.height - 10.dp.toPx(), size.height)
        onDrawBehind {
            drawRect(around)
            drawRect(below)
        }
    }
