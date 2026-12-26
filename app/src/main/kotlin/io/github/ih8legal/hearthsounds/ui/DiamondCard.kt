package io.github.ih8legal.hearthsounds.ui

import android.view.Surface
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.withInfiniteAnimationFrameNanos
import androidx.compose.foundation.AndroidEmbeddedExternalSurface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.IntSize
import io.github.ih8legal.hearthsounds.models.DiamondScene
import io.github.ih8legal.hearthsounds.models.DiamondStage
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.withContext
import java.util.concurrent.Executors

/** As good as nothing. Android doesn't get something ready that it doesn't have to show at all. */
private const val HARDLY = 0.01f

private const val MOST_STARTS = 3

/**
 * A diamond card that moves. It can't be seen before it is drawn for the first time.
 *
 * @param modifier has to give it the proportions of a card's picture
 */
@Composable
fun DiamondCard(
    card: MovingScene,
    name: String,
    modifier: Modifier,
) = key(card) {
    val isDrawn = card.isDrawn.collectAsState().value == true
    val alpha by animateFloatAsState(if (isDrawn) 1f else HARDLY)
    val picture =
        Modifier.testTag("moving art").semantics {
            contentDescription = name
            role = Role.Image
        }
    AndroidEmbeddedExternalSurface(
        modifier.then(if (isDrawn) picture else Modifier).graphicsLayer { this.alpha = alpha },
        isOpaque = false,
    ) {
        onSurface { surface, width, height ->
            var size by mutableStateOf(IntSize(width, height))
            io.github.ih8legal.hearthsounds.Moves.say("surface $width x $height")
            surface.onChanged { nowWide, nowHigh -> size = IntSize(nowWide, nowHigh) }
            // Android can take away what is on the graphics chip. Then it starts again, and until then the last picture stays.
            repeat(MOST_STARTS) {
                try {
                    play(card.scene, surface, { size }) { card.isDrawn.value = true }
                } catch (e: IllegalStateException) {
                    io.github.ih8legal.hearthsounds.Moves.say("stopped by $e")
                    currentCoroutineContext().ensureActive() // Without its part of the screen it is no wonder.
                }
            }
            card.isDrawn.value = false
        }
    }
}

/**
 * Draws the scene until it isn't on the screen any longer.
 *
 * @param size how large its part of the screen is now
 */
private suspend fun play(
    scene: DiamondScene,
    surface: Surface,
    size: () -> IntSize,
    onDrawn: () -> Unit,
) {
    // Everything that has to do with OpenGL happens on a thread of its own.
    Executors.newSingleThreadExecutor { Thread(it, "diamond card") }.asCoroutineDispatcher().use { thread ->
        var stage: DiamondStage? = null
        try {
            withContext(thread) { stage = DiamondStage(surface, scene) }
            val phone = currentCoroutineContext()[MotionDurationScale]
            // It stands still while the phone's animations are switched off.
            val stands = snapshotFlow { phone?.scaleFactor == 0f }
            combine(stands, snapshotFlow(size)) { still, now -> still to now }.collectLatest { (still, now) ->
                io.github.ih8legal.hearthsounds.Moves.say("still $still size $now after ${io.github.ih8legal.hearthsounds.Moves.frames} frames")
                do {
                    checkNotNull(stage).draw(thread, scene, now)
                    io.github.ih8legal.hearthsounds.Moves.frames++
                    onDrawn()
                    if (!still) withInfiniteAnimationFrameNanos(scene.clock::goTo)
                } while (!still)
            }
        } finally {
            io.github.ih8legal.hearthsounds.Moves.say("closed after ${io.github.ih8legal.hearthsounds.Moves.frames} frames")
            withContext(NonCancellable + thread) { stage?.close() }
        }
    }
}

private suspend fun DiamondStage.draw(
    thread: CoroutineDispatcher,
    scene: DiamondScene,
    size: IntSize,
) {
    val (moment, seconds) = scene.clock.moment to scene.clock.seconds
    withContext(thread) { draw(size.width, size.height, moment, seconds) }
}
