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
import androidx.compose.ui.geometry.Size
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
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.cards.GoldenCardPainter
import io.github.ih8legal.hearthsounds.cards.WholeCardFetcher
import io.github.ih8legal.hearthsounds.cards.becomesHero
import io.github.ih8legal.hearthsounds.cards.isSkin
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.models.DiamondScene
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.flowOf

/** The ways to look at a card, in the order in which they are offered. */
enum class CardView(
    val version: ArtVersion,
    /** The card itself, or only its art. */
    val isWhole: Boolean,
    @param:StringRes val label: Int,
) {
    CARD(ArtVersion.NORMAL, isWhole = true, R.string.whole_card),
    GOLDEN_CARD(ArtVersion.GOLDEN, isWhole = true, R.string.golden_card),
    DIAMOND_CARD(ArtVersion.DIAMOND, isWhole = true, R.string.diamond_card),

    /** What someone who plays it looks like then. */
    HERO(ArtVersion.NORMAL, isWhole = true, R.string.hero),
    ART(ArtVersion.NORMAL, isWhole = false, R.string.art),
    GOLDEN_ART(ArtVersion.GOLDEN, isWhole = false, R.string.golden_art),
    SIGNATURE_ART(ArtVersion.SIGNATURE, isWhole = false, R.string.signature_art),
}

/** What there is to see of a card on this phone. */
fun Card.views(details: Boolean): List<CardView> {
    if (!details) return listOf(CardView.ART)
    val versions = ArtVersion.of(this).filter { canDrawLooks || it == ArtVersion.NORMAL || it == ArtVersion.DIAMOND }
    return CardView.entries.filter {
        when (it) {
            CardView.GOLDEN_CARD -> it.version in versions && !isSkin
            CardView.HERO -> becomesHero
            else -> it.version in versions
        }
    }
}

/** Something that moves. */
sealed interface Moving {
    val size: Size
}

/** Golden or signature art, on its own or on a whole card. */
class MovingPicture(
    val painter: Painter,
    /** Tells it what time it is, in nanoseconds. */
    val goTo: (Long) -> Unit,
) : Moving {
    override val size get() = painter.intrinsicSize
}

/** A diamond card, which a [DiamondCard] draws. */
class MovingScene(
    val scene: DiamondScene,
) : Moving {
    override val size get() = Size(WholeCardFetcher.LARGE.toFloat(), WholeCardFetcher.LARGE / CardBox.RATIO)

    /**
     * Whether it can be seen now. It takes a moment to get everything on the graphics chip. If the phone doesn't manage
     * that, or can't go on later, this is false.
     */
    val isDrawn = MutableStateFlow<Boolean?>(null)
}

/**
 * A version of a card that moves.
 *
 * @property shown while another version is [loading] this is still the last one, and before that there is none
 * @property scene what a [DiamondCard] has to draw. It is [shown] as soon as it can be seen.
 */
class MovingArt(
    val shown: Moving?,
    val scene: MovingScene?,
    val loading: Boolean,
    val retry: () -> Unit,
)

/** Loads a view of a card and keeps it moving, or gives null for the normal ones, which are plain pictures. */
@Composable
fun movingArt(
    card: Card,
    view: CardView,
    index: CardIndex,
): MovingArt? = if (view.version != ArtVersion.NORMAL) loadedArt(card, view, index) else null

@Composable
private fun loadedArt(
    card: Card,
    view: CardView,
    index: CardIndex,
): MovingArt {
    val app = LocalContext.current.applicationContext as App
    var shown by remember(card.id, view.isWhole) { mutableStateOf<Moving?>(null) }
    var scene by remember(card.id, view.isWhole) { mutableStateOf<MovingScene?>(null) }
    var loading by remember { mutableStateOf(true) }
    var tries by remember { mutableIntStateOf(0) }
    LaunchedEffect(card.id, view, index, tries) {
        loading = true
        io.github.ih8legal.hearthsounds.Moves.say("loading ${card.name} $view")
        val loaded = runCatching { app.load(card, view, index) }
        io.github.ih8legal.hearthsounds.Moves.say("loaded $view ${loaded.exceptionOrNull()}")
        currentCoroutineContext().ensureActive() // If nobody waits for it any longer, it didn't fail.
        val next = loaded.getOrNull()
        // If the same scene is still there, it just goes on.
        val same = scene?.takeIf { it.scene === (next as? MovingScene)?.scene && it.isDrawn.value != false }
        scene = same ?: next as? MovingScene
        (scene?.isDrawn ?: flowOf(next != null)).filterNotNull().collect { canBeSeen ->
            shown = if (canBeSeen) scene ?: next else null
            if (!canBeSeen) scene = null // The next try starts from the beginning.
            loading = false
        }
    }
    LaunchedEffect(shown) {
        val picture = shown as? MovingPicture ?: return@LaunchedEffect // A scene draws itself.
        val phone = currentCoroutineContext()[MotionDurationScale]
        // It stands still while the phone's animations are switched off.
        snapshotFlow { phone?.scaleFactor == 0f }.collectLatest { still ->
            while (!still) withInfiniteAnimationFrameNanos(picture.goTo)
        }
    }
    return MovingArt(shown, scene, loading) { tries++ }
}

private suspend fun App.load(
    card: Card,
    view: CardView,
    index: CardIndex,
): Moving =
    when {
        view == CardView.DIAMOND_CARD -> MovingScene(diamonds.load(card, index, WholeCardFetcher.LARGE))
        canDrawLooks -> loadPicture(card, view, index)
        else -> throw UnsupportedOperationException("Android can't draw $view before version 13")
    }

@RequiresApi(Build.VERSION_CODES.TIRAMISU)
private suspend fun App.loadPicture(
    card: Card,
    view: CardView,
    index: CardIndex,
): MovingPicture =
    coroutineScope {
        val frame = if (view.isWhole) async { cards.goldenFrame(card, index, WholeCardFetcher.LARGE) } else null
        val art = LookPainter(art.load(card, view.version, index).getOrThrow(), withBars = view.isWhole)
        MovingPicture(if (frame == null) art else GoldenCardPainter(art, frame.await())) { art.seconds = art.art.seconds(it) }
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
    } else if (art.shown == null) {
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
