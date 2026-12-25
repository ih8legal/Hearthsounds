package io.github.ih8legal.hearthsounds.ui

import android.os.Build
import androidx.annotation.RequiresApi
import androidx.annotation.StringRes
import androidx.compose.animation.core.withInfiniteAnimationFrameNanos
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.R
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.art.LookPainter
import io.github.ih8legal.hearthsounds.art.canDrawLooks
import io.github.ih8legal.hearthsounds.cards.GoldenCardPainter
import io.github.ih8legal.hearthsounds.cards.WholeCardFetcher
import io.github.ih8legal.hearthsounds.cards.hasGoldenFrame
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.collectLatest

/** The ways to look at a card, in the order in which they are offered. */
enum class CardView(
    val version: ArtVersion,
    /** The card itself, or only its art. */
    val isWhole: Boolean,
    @param:StringRes val label: Int,
) {
    CARD(ArtVersion.NORMAL, isWhole = true, R.string.whole_card),
    GOLDEN_CARD(ArtVersion.GOLDEN, isWhole = true, R.string.golden_card),
    ART(ArtVersion.NORMAL, isWhole = false, R.string.art),
    GOLDEN_ART(ArtVersion.GOLDEN, isWhole = false, R.string.golden_art),
    SIGNATURE_ART(ArtVersion.SIGNATURE, isWhole = false, R.string.signature_art),
}

/** What there is to see of a card on this phone. */
fun Card.views(details: Boolean): List<CardView> {
    if (!details) return listOf(CardView.ART)
    val versions = if (canDrawLooks) ArtVersion.of(this) else listOf(ArtVersion.NORMAL)
    return CardView.entries.filter { it.version in versions && (it != CardView.GOLDEN_CARD || hasGoldenFrame) }
}

/**
 * Golden or signature art, on its own or on a whole card.
 *
 * @property painter draws it. While another version is [loading] this is still the last one, and before that there is none.
 */
class MovingArt(
    val painter: Painter?,
    val loading: Boolean,
    val retry: () -> Unit,
)

/** Loads a view of a card and keeps it moving, or gives null for the normal ones, which are plain pictures. */
@Composable
fun movingArt(
    card: Card,
    view: CardView,
    index: CardIndex,
): MovingArt? = if (view.version != ArtVersion.NORMAL && canDrawLooks) loadedArt(card, view, index) else null

/** What is shown, and the art in it, which has to know what time it is. */
private class Moving(
    val painter: Painter,
    val art: LookPainter,
)

@RequiresApi(Build.VERSION_CODES.TIRAMISU)
@Composable
private fun loadedArt(
    card: Card,
    view: CardView,
    index: CardIndex,
): MovingArt {
    val app = LocalContext.current.applicationContext as App
    var shown by remember(card.id, view.isWhole) { mutableStateOf<Moving?>(null) }
    var loading by remember { mutableStateOf(true) }
    var tries by remember { mutableIntStateOf(0) }
    LaunchedEffect(card.id, view, index, tries) {
        loading = true
        val loaded = runCatching { app.load(card, view, index) }
        currentCoroutineContext().ensureActive() // If nobody waits for it any longer, it didn't fail.
        shown = loaded.getOrNull()
        loading = false
    }
    LaunchedEffect(shown) {
        val art = shown?.art ?: return@LaunchedEffect
        val phone = currentCoroutineContext()[MotionDurationScale]
        // It stands still while the phone's animations are switched off.
        snapshotFlow { phone?.scaleFactor == 0f }.collectLatest { still ->
            while (!still) withInfiniteAnimationFrameNanos { art.seconds = art.art.seconds(it) }
        }
    }
    return MovingArt(shown?.painter, loading) { tries++ }
}

@RequiresApi(Build.VERSION_CODES.TIRAMISU)
private suspend fun App.load(
    card: Card,
    view: CardView,
    index: CardIndex,
): Moving =
    coroutineScope {
        val frame = if (view.isWhole) async { cards.goldenFrame(card, index, WholeCardFetcher.LARGE) } else null
        val art = LookPainter(art.load(card, view.version, index).getOrThrow(), withBars = view.isWhole)
        Moving(if (frame == null) art else GoldenCardPainter(art, frame.await()), art)
    }

/** Goes on top of the art until the version that was asked for is there. */
@Composable
fun MovingArtStatus(
    art: MovingArt,
    modifier: Modifier,
) {
    if (art.loading) {
        Box(
            modifier.testTag("loading art").size(56.dp).background(Color.Black.copy(alpha = 0.5f), CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            CircularProgressIndicator(Modifier.size(32.dp), color = Color.White)
        }
    } else if (art.painter == null) {
        Surface(art.retry, modifier, shape = CircleShape, color = extraColors.card) {
            Row(
                Modifier.heightIn(min = 48.dp).padding(start = 16.dp, end = 20.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(painterResource(R.drawable.ic_retry), null)
                Text(stringResource(R.string.couldnt_load))
            }
        }
    }
}
