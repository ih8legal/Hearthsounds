package io.github.ih8legal.hearthsounds.ui

import android.graphics.Bitmap
import android.graphics.BlurMaskFilter
import android.graphics.Paint
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animate
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.absoluteOffset
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.wrapContentSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.AbsoluteAlignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.lerp
import androidx.compose.ui.graphics.GraphicsLayerScope
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.testTag
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.round
import androidx.compose.ui.unit.toSize
import androidx.compose.ui.util.lerp
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.landing.Dust
import io.github.ih8legal.hearthsounds.landing.Flight
import io.github.ih8legal.hearthsounds.landing.Landing
import io.github.ih8legal.hearthsounds.landing.Puff
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.random.Random

/** How far above the page the eye is, in the game's unit. A card grows on its way up because it comes closer. */
private const val EYE = 16f

/** How far a shadow moves away from its card for each unit of height, to the right and down. */
private val LIGHT = Offset(0.12f, 0.16f)

/**
 * A card that was just picked in the library. It rises, and comes down hard on its page, like a minion that is played in
 * the game.
 *
 * @property from its place in the library, on the whole screen, or null if it should just be there
 */
@Stable
class Arrival(
    val card: Card,
    val from: Rect?,
) {
    val landing = Landing.of(card.cost)

    /** Where the card is on its page. It isn't known before that is there. */
    var to by mutableStateOf<Rect?>(null)

    var hasLanded by mutableStateOf(from == null)

    /** Whether it can be seen between the library and its page. */
    val isFlying: Boolean get() = !hasLanded && to != null

    /** Whether its place in the library is empty. When it has landed, the library can show it again. */
    val hasLeft: Boolean get() = hasTakenOff && !hasLanded

    /** Whether it covers its place in the library, so that it can go away there. */
    var hasTakenOff by mutableStateOf(false)

    /** The dust it stirs up, as long as there is some. */
    var puffs by mutableStateOf<List<Puff>>(emptyList())

    /** How far the page is pushed away by the landing, in dp. */
    var shake by mutableStateOf(Offset.Zero)
}

/** The place of something on the whole screen, even if a part of it is cut off. */
fun LayoutCoordinates.place(): Rect? = if (isAttached) Rect(positionInRoot(), size.toSize()) else null

/** Shows the card on its way. It has to cover the whole screen. */
@Composable
fun FlyingCard(
    arrival: Arrival,
    index: CardIndex,
) {
    val from = arrival.from ?: return
    val to = arrival.to ?: return
    var seconds by remember(arrival) { mutableFloatStateOf(0f) }
    LaunchedEffect(arrival) {
        withFrameNanos {} // Now it is on the screen, right above the one in the library.
        arrival.hasTakenOff = true
        animate(0f, Flight.LASTS, animationSpec = tween((Flight.LASTS * 1000).toInt(), easing = LinearEasing)) { now, _ -> seconds = now }
        arrival.hasLanded = true
    }
    val density = LocalDensity.current
    val unit = to.width / CardBox.CARD.width

    /** Moves something from the card's place on the page to where it is now. */
    fun GraphicsLayerScope.fly(aside: Offset) {
        val now = Flight.at(seconds)
        val middle = lerp(from.center, to.center, now.way) + aside * (now.height * unit)
        translationX = middle.x - to.center.x
        translationY = middle.y - to.center.y
        scaleX = lerp(from.width / to.width, 1f, now.way)
        scaleY = scaleX
    }
    Box(
        Modifier
            .fillMaxSize()
            // The second of two quick taps isn't meant for the page that is there by then.
            .pointerInput(Unit) { awaitPointerEventScope { while (true) awaitPointerEvent().changes.forEach { it.consume() } } },
        contentAlignment = AbsoluteAlignment.TopLeft,
    ) {
        Box(
            Modifier
                .absoluteOffset { to.topLeft.round() }
                // The card is higher than the screen when the phone lies on its side.
                .wrapContentSize(AbsoluteAlignment.TopLeft, unbounded = true)
                .size(with(density) { to.size.toDpSize() })
                // Whoever listens to the screen only finds the card on its page.
                .clearAndSetSemantics { testTag = "flying card" },
        ) {
            Image(
                shadow,
                contentDescription = null,
                Modifier.fillMaxSize().graphicsLayer {
                    fly(LIGHT)
                    val now = Flight.at(seconds)
                    // The more a card is tilted, the less light it stops.
                    scaleX *= cos(now.roll * PI.toFloat() / 180)
                    scaleY *= cos(now.pitch * PI.toFloat() / 180)
                    alpha = (now.height / 6).coerceAtMost(0.4f)
                },
                contentScale = ContentScale.FillBounds,
            )
            WholeCardImage(
                arrival.card,
                index,
                Modifier.fillMaxSize().graphicsLayer {
                    fly(Offset.Zero)
                    val now = Flight.at(seconds)
                    scaleX *= EYE / (EYE - now.height)
                    scaleY = scaleX
                    rotationX = -now.pitch
                    rotationY = now.roll
                    cameraDistance = EYE * unit / 72 // Android counts it in 72 pixels.
                },
                large = true,
            )
        }
    }
}

/** The shadow of any card. It is small, because it is blurred anyway. */
private val shadow: ImageBitmap by lazy {
    val (width, height) = 200 to (200 / CardBox.RATIO).roundToInt()
    val edge = width * CARD_EDGE
    val picture = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
    val soft = Paint().apply { maskFilter = BlurMaskFilter(edge * 0.6f, BlurMaskFilter.Blur.NORMAL) }
    android.graphics.Canvas(picture).drawRoundRect(edge, edge * 2, width - edge, height - edge, edge, edge, soft)
    picture.asImageBitmap()
}

private const val LATE_MS = 150L

/** Waits until the card has landed, and then makes its page shake and stirs up the dust. Without a flight nothing happens. */
suspend fun Arrival.land(
    app: App,
    index: CardIndex,
) = coroutineScope {
    if (from == null) return@coroutineScope
    val picture = launch { runCatching { app.cards.dust(index) } } // Usually the library has loaded it before.
    snapshotFlow { hasLanded }.first { it }
    launch {
        if (landing.shake > 0) {
            animate(1f, 0f, animationSpec = tween((landing.shakes * 1000).toInt(), easing = LinearEasing)) { much, _ ->
                shake = Offset(Random.nextFloat() * 2 - 1, Random.nextFloat() * 2 - 1) * (landing.shake * much)
            }
        }
        shake = Offset.Zero
    }
    withTimeoutOrNull(LATE_MS) { picture.join() } ?: return@coroutineScope // Dust that comes later would look odd.
    val dust = Dust(landing)
    animate(0f, dust.lasts, animationSpec = tween((dust.lasts * 1000).toInt(), easing = LinearEasing)) { now, _ -> puffs = dust.at(now) }
    puffs = emptyList()
}

/** Loads what every landing needs, so that the first card doesn't have to do without. */
suspend fun App.prepareLandings(index: CardIndex) {
    runCatching { cards.dust(index) }
    Landing.entries.forEach { thuds.prepare(it, index) }
}

/** Gives the arriving card its place on its page, and lets the dust rise behind it. */
@Composable
fun Modifier.landingPlace(
    arrival: Arrival?,
    index: CardIndex,
): Modifier {
    if (arrival?.from == null) return this
    val app = LocalContext.current.applicationContext as App
    var clouds by remember(arrival) { mutableStateOf<ImageBitmap?>(null) }
    LaunchedEffect(arrival) { clouds = runCatching { app.cards.dust(index).asImageBitmap() }.getOrNull() }
    return onGloballyPositioned { if (!arrival.hasLanded) arrival.to = it.place() }
        .drawBehind { clouds?.let { dust(it, arrival.puffs) } }
        .graphicsLayer { alpha = if (arrival.hasLanded) 1f else 0f }
}

/** @param clouds four pictures of clouds, two by two */
private fun DrawScope.dust(
    clouds: ImageBitmap,
    puffs: List<Puff>,
) {
    val box = CardBox.CARD
    val unit = size.width / box.width
    // The middle of the card isn't the middle of its picture, because more sticks out of it at some sides.
    val middle = Offset(-box.left * unit, (box.bottom + box.height) * unit)
    val part = IntSize(clouds.width / 2, clouds.height / 2)
    for (puff in puffs) {
        val wide = (puff.size * unit).roundToInt()
        withTransform({
            translate(middle.x + puff.right * unit, middle.y - puff.up * unit)
            rotate(puff.turn, Offset.Zero)
        }) {
            drawImage(
                clouds,
                srcOffset = IntOffset(puff.picture % 2 * part.width, puff.picture / 2 * part.height),
                srcSize = part,
                dstOffset = IntOffset(-wide / 2, -wide / 2),
                dstSize = IntSize(wide, wide),
                alpha = puff.alpha,
            )
        }
    }
}
