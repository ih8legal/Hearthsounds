package io.github.ih8legal.hearthsounds.ui

import android.view.Surface
import androidx.annotation.VisibleForTesting
import androidx.compose.foundation.AndroidEmbeddedExternalSurface
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.util.lerp
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.entrances.EntranceScene
import io.github.ih8legal.hearthsounds.entrances.EntranceStage
import io.github.ih8legal.hearthsounds.landing.Flight
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withContext
import java.util.concurrent.Executors
import kotlin.math.min

/**
 * How one of the best minions comes into play. This takes the place of its landing: first it looks like on the game's
 * board, and then the card takes its place.
 */
@Stable
class OwnEntrance {
    /** What it takes to play it, once that is loaded. */
    var scene by mutableStateOf<EntranceScene?>(null)

    /** Whether it can start right away. */
    var isReady by mutableStateOf(false)

    /** How many seconds ago it started. */
    var moment by mutableDoubleStateOf(0.0)

    /** When the card starts to take the minion's place. */
    private var ends by mutableDoubleStateOf(Double.MAX_VALUE)

    /** How far that is, from 0 to 1. */
    val change: Float get() = ((moment - ends) / CHANGES).coerceIn(0.0, 1.0).toFloat()

    fun start() {
        val entrance = scene?.entrance ?: return
        moment = 0.0
        ends = entrance.isOver.toDouble()
    }

    /** Somebody has seen enough of it. */
    fun skip() {
        if (moment < ends) ends = moment
    }

    /** What the board around it is multiplied with. */
    val shade: Color
        get() {
            val (red, green, blue) = scene?.entrance?.shade?.at(moment) ?: return Color.White
            fun Float.share() = coerceIn(0f, 1f)
            return lerp(Color(red.share(), green.share(), blue.share()), Color.White, change)
        }

    /** How far everything is pushed about at most, in the game's unit. */
    val quake: Float get() = (scene?.entrance?.shake?.at(moment)?.first() ?: 0f) * (1 - change)

    companion object {
        /** For how many seconds a card hangs in the air at most, until this is loaded. An emulator needs much longer than a phone. */
        @VisibleForTesting
        var patience = Flight.HANGS_LONGER

        /** So many seconds pass until the card is there. */
        const val CHANGES = 0.45

        /** How large the minion is, compared with the card. */
        const val SMALL = 0.38f

        /** How much closer the scene seems to come while the card grows. */
        const val CLOSER = 1.3f
    }
}

/** Loads what the entrance needs. Without that, the card lands like any other. */
suspend fun App.prepareEntrance(
    arrival: Arrival,
    index: CardIndex,
) {
    io.github.ih8legal.hearthsounds.Moves.say("loading ${arrival.card.name}")
    val own = arrival.own ?: return
    val scene =
        try {
            entrances.load(arrival.card, index)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            io.github.ih8legal.hearthsounds.Moves.say("NOT LOADED ${e.stackTraceToString().take(900)}")
            null
        }
    if (scene != null) own.scene = scene else arrival.own = null
    io.github.ih8legal.hearthsounds.Moves.say("scene loaded ${scene != null}")
}

/** As sharp as this is enough, in pixels. Everything in there moves. */
private const val WIDEST = 1080

/** How far the page moves for each of the game's units, and at most, in dp. */
private const val SHAKES = 45f
private const val MOST_SHAKE = 14f

/**
 * Plays the entrance over the board. What isn't a part of it can be seen through.
 *
 * @param modifier has to make it as large as the board
 */
@Composable
fun EntranceOnBoard(
    arrival: Arrival,
    modifier: Modifier,
) {
    val own = arrival.own ?: return
    val scene = own.scene ?: return
    var place by remember { mutableStateOf(Rect.Zero) }
    AndroidEmbeddedExternalSurface(
        modifier
            .onGloballyPositioned { if (!arrival.hasLanded) place = it.place() ?: Rect.Zero }
            .pointerInput(own) { detectTapGestures { arrival.skip() } }
            .graphicsLayer {
                alpha = 1 - own.change
                scaleX = lerp(1f, OwnEntrance.CLOSER, own.change)
                scaleY = scaleX
            },
        isOpaque = false,
        surfaceSize = place.sharpEnough(),
    ) {
        onSurface { surface, width, height ->
            var size by mutableStateOf(IntSize(width, height))
            surface.onChanged { nowWide, nowHigh -> size = IntSize(nowWide, nowHigh) }
            try {
                play(arrival, own, scene, surface, { size }) { arrival.to?.within(place) ?: (0.5f to 0.5f) }
            } catch (e: IllegalStateException) {
                io.github.ih8legal.hearthsounds.Moves.say("FAILED ${e.stackTraceToString().take(900)}")
                currentCoroutineContext().ensureActive() // Without its part of the screen it is no wonder.
            } finally {
                // Whatever happened, the card has to be there in the end.
                if (arrival.own === own) arrival.own = null
            }
        }
    }
}

private fun Rect.sharpEnough(): IntSize {
    if (isEmpty || width <= WIDEST) return IntSize.Zero // as large as it is
    return IntSize(WIDEST, (height * WIDEST / width).toInt())
}

/** Where the middle of the card is in something else, from its lower left corner. */
private fun Rect.within(other: Rect): Pair<Float, Float>? {
    if (other.isEmpty) return null
    val (right, up) = with(CardBox.CARD) { -left / width to -bottom / height }
    return (left + width * right - other.left) / other.width to 1 - (bottom - height * up - other.top) / other.height
}

/**
 * Gets everything ready, waits until the card is above its place, and then plays its entrance.
 *
 * @param size how large its part of the screen is now
 * @param middle where the minion lands in there
 */
private suspend fun play(
    arrival: Arrival,
    own: OwnEntrance,
    scene: EntranceScene,
    surface: Surface,
    size: () -> IntSize,
    middle: () -> Pair<Float, Float>,
) {
    // Everything that has to do with OpenGL happens on a thread of its own.
    Executors.newSingleThreadExecutor { Thread(it, "entrance") }.asCoroutineDispatcher().use { thread ->
        var stage: EntranceStage? = null
        try {
            withContext(thread) { stage = EntranceStage(surface, scene) }
            io.github.ih8legal.hearthsounds.Moves.say("stage is ready")
            own.isReady = true
            snapshotFlow { arrival.hasLanded }.first { it }
            if (arrival.own !== own) return@use // It took too long, so the card has just landed.
            own.start()
            io.github.ih8legal.hearthsounds.Moves.say("starts, over at ${scene.entrance.isOver}")
            var painted = 0
            val start = withFrameNanos { it }
            while (own.change < 1) {
                val (moment, place) = own.moment to middle()
                val (width, height) = size()
                withContext(thread) { checkNotNull(stage).draw(width, height, place, moment) }
                painted++
                withFrameNanos { own.moment = (it - start) / 1e9 }
                arrival.pushAbout(min(own.quake * SHAKES, MOST_SHAKE))
            }
        } finally {
            arrival.pushAbout(0f)
            io.github.ih8legal.hearthsounds.Moves.say("over")
            withContext(NonCancellable + thread) { stage?.close() }
        }
    }
}

/** The game makes its board darker for some entrances, or gives it another color. */
fun Modifier.shadedBy(arrival: Arrival?): Modifier =
    if (arrival?.own == null) {
        this
    } else {
        drawWithContent {
            drawContent()
            val shade = arrival.own?.takeIf { arrival.hasLanded }?.shade ?: Color.White
            if (shade != Color.White) drawRect(shade, blendMode = BlendMode.Modulate)
        }
    }
