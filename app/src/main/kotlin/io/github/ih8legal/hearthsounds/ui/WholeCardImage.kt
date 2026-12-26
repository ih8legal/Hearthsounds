package io.github.ih8legal.hearthsounds.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import coil3.compose.asPainter
import coil3.imageLoader
import coil3.memory.MemoryCache
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.cards.WholeCard
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex

/** Where a card's body is in its picture. What sticks out of it, such as the mana gem, has the rest of the room. */
const val CARD_EDGE = 0.08f

/**
 * A whole card, as large as there is room.
 *
 * @param large see [WholeCard]. The small picture from the library is shown until this one is there.
 * @param onBoard if it should look like it does on the board of the game, once it was played
 */
@Composable
fun WholeCardImage(
    card: Card,
    index: CardIndex,
    modifier: Modifier,
    large: Boolean = false,
    onBoard: Boolean = false,
    onSize: (Size) -> Unit = {},
) {
    val context = LocalContext.current
    val whole = WholeCard(card, index, large, onBoard)
    val small =
        remember(whole) {
            context.imageLoader.memoryCache
                ?.get(MemoryCache.Key(WholeCard(card, index, onBoard = onBoard).key))
                ?.image
                ?.asPainter(context)
        }
    var failed by remember(whole) { mutableStateOf(false) }
    val blank = BlankCard(MaterialTheme.colorScheme.surfaceVariant)
    Box(modifier, contentAlignment = Alignment.Center) {
        AsyncImage(
            model = whole,
            contentDescription = card.name,
            modifier = Modifier.fillMaxSize(),
            placeholder = small ?: blank,
            error = small ?: blank,
            onSuccess = { onSize(it.painter.intrinsicSize) },
            onError = { if (small == null) failed = true else onSize(small.intrinsicSize) },
            filterQuality = FilterQuality.Medium,
        )
        if (failed) {
            Text(
                card.name,
                Modifier.fillMaxWidth().padding(horizontal = 24.dp).clearAndSetSemantics {},
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }
    }
}

/** Keeps a card's place until its picture is there. */
private data class BlankCard(
    private val color: Color,
) : Painter() {
    override val intrinsicSize = Size(CardBox.RATIO * 1000, 1000f)

    override fun DrawScope.onDraw() {
        val edge = size.width * CARD_EDGE
        drawRoundRect(color, Offset(edge, edge * 2), Size(size.width - 2 * edge, size.height - edge * 3), CornerRadius(edge))
    }
}
