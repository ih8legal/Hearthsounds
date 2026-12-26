package io.github.ih8legal.hearthsounds.ui

import android.graphics.Bitmap
import android.graphics.BlurMaskFilter
import android.graphics.Paint
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animate
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.gestures.detectTapGestures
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
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.GraphicsLayerScope
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.changedToDown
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
import androidx.compose.ui.unit.toIntSize
import androidx.compose.ui.unit.toSize
import androidx.compose.ui.util.lerp
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.cards.becomesHero
import io.github.ih8legal.hearthsounds.cards.isSkin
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
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.random.Random

/** How far above the page the eye is, in the game's unit. A card grows on its way up because it comes closer. */
private const val EYE = 16f

/** How far a shadow moves away from its card for each unit of height, to the right and down. */
private val LIGHT = Offset(0.12f, 0.16f)
private const val SHADE = 0.45f

/** How wide the cracks are that an expensive card makes, in the same unit. */
private const val CRACKS = 6.6f

/**
 * A card that was just picked in the library. Like in the game, minions rise and then come down hard on their page, or
 * come into play in their own way. A card that makes someone another hero turns into that one on the way, and comes back
 * once the hero is gone. Other cards only go there.
 *
 * @property from its place in the library, on the whole screen, or null if it should just be there
 * @param waits if its sound has to be loaded before it can land
 */
@Stable
class Arrival(
    val card: Card,
    val from: Rect?,
    waits: Boolean = false,
) {
    val becomesHero = from != null && card.becomesHero

    /** How it lands, if it does. */
    val landing =
        when {
            from == null -> null
            becomesHero -> Landing.HEAVY
            else -> Landing.of(card.type, card.cost)
        }

    /** How much of the hero is still there, from 1 to 0. */
    var hero by mutableFloatStateOf(if (becomesHero) 1f else 0f)

    /** Its own way to come into play, if it has one. This is gone when it is over, or if it couldn't be loaded in time. */
    var own by mutableStateOf(if (landing != null && card.scene != null) OwnEntrance() else null)

    /** Whether its sound can be played now, if there is any. */
    var hasSound by mutableStateOf(!waits)

    /** Whether somebody doesn't want to wait. */
    var isHurried by mutableStateOf(false)

    /** Whether it may come down. Before that it hangs above its place, but not for long. */
    val mayLand: Boolean get() = isHurried || (hasSound && own?.isReady != false)

    /** Where the card is on its page. It isn't known before that is there. */
    var to by mutableStateOf<Rect?>(null)

    /** Whether it has come down. If it has its own way to come into play, that starts now. */
    var hasLanded by mutableStateOf(from == null)

    /** How much of the card is on its page, from 0 to 1. Before that there is what it looks like in play. */
    val shown: Float get() = if (!hasLanded) 0f else own?.change ?: (1 - hero)

    /** Whether nothing covers the card any longer, and nothing moves it. */
    val isOver: Boolean get() = hasLanded && own == null && hero == 0f

    /** Somebody has seen enough. */
    fun skip() {
        isHurried = true
        own?.skip()
    }

    /** Whether it can be seen between the library and its page. */
    val isFlying: Boolean get() = !hasLanded && to != null

    /** Whether its place in the library is empty. When it has landed, the library can show it again. */
    val hasLeft: Boolean get() = hasTakenOff && !hasLanded

    /** Whether it covers its place in the library, so that it can go away there. */
    var hasTakenOff by mutableStateOf(false)

    /** The dust it stirs up, as long as there is some, and what that looks like. */
    var puffs by mutableStateOf<List<Puff>>(emptyList())
    var clouds by mutableStateOf<ImageBitmap?>(null)

    /** How much the cracks in the board still glow, from 1 to 0, and what they look like. */
    var glow by mutableFloatStateOf(0f)
    var cracks by mutableStateOf<ImageBitmap?>(null)

    /** How far the page is pushed away by the landing, in dp. */
    var shake by mutableStateOf(Offset.Zero)

    /** The most that it can be pushed away now. */
    var quake by mutableFloatStateOf(0f)

    /** Pushes the page somewhere else, but not farther than this, in dp. */
    fun pushAbout(most: Float) {
        quake = most
        shake = if (most > 0) Offset(Random.nextFloat() * 2 - 1, Random.nextFloat() * 2 - 1) * most else Offset.Zero
    }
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
    var now by remember(arrival) { mutableStateOf(Flight.START) }
    var gone by remember(arrival) { mutableFloatStateOf(0f) }
    var turned by remember(arrival) { mutableFloatStateOf(0f) }
    LaunchedEffect(arrival) {
        withFrameNanos {} // Now it is on the screen, right above the one in the library.
        arrival.hasTakenOff = true
        if (arrival.landing == null) {
            pass(Flight.GLIDES) { now = Flight.glide(it) }
        } else {
            pass(Flight.RISES) { now = Flight.rise(it) }
            val hung = hang(arrival) { now = Flight.hang(it) }
            if (arrival.own?.isReady == true) {
                pass(GOES) { gone = it / GOES }
            } else {
                arrival.own = null
                // It hangs there until it has turned around, and the other side shows the hero.
                if (arrival.becomesHero) pass(TURNS) { turned = AROUND * it / TURNS }
                pass(Flight.FALLS) { now = Flight.fall(it, hung) }
            }
        }
        arrival.hasLanded = true
    }
    val density = LocalDensity.current
    val unit = to.width / CardBox.CARD.width

    /** Moves something from the card's place on the page to where it is now. */
    fun GraphicsLayerScope.fly(aside: Offset) {
        val middle = lerp(from.center, to.center, now.way) + aside * (now.height * unit)
        translationX = middle.x - to.center.x
        translationY = middle.y - to.center.y
        scaleX = lerp(from.width / to.width, 1f, now.way) * lerp(1f, OwnEntrance.SMALL, gone)
        scaleY = scaleX
        alpha = 1 - gone * gone
    }
    Box(
        Modifier
            .fillMaxSize()
            // The second of two quick taps isn't meant for the page that is there by then. It means that somebody is in a hurry.
            .pointerInput(arrival) {
                awaitPointerEventScope {
                    while (true) {
                        val changes = awaitPointerEvent().changes
                        if (changes.any { it.changedToDown() }) arrival.isHurried = true
                        changes.forEach { it.consume() }
                    }
                }
            },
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
            if (!arrival.card.isSkin) {
                Image(
                    shadow,
                    contentDescription = null,
                    Modifier.fillMaxSize().graphicsLayer {
                        fly(LIGHT)
                        // The more a card is tilted, the less light it stops.
                        scaleX *= cos(now.roll * PI.toFloat() / 180)
                        scaleY *= cos(now.pitch * PI.toFloat() / 180)
                        alpha *= SHADE * now.way
                    },
                    contentScale = ContentScale.FillBounds,
                )
            }
            for (side in if (arrival.becomesHero) 0..1 else 0..0) {
                WholeCardImage(
                    arrival.card,
                    index,
                    Modifier.fillMaxSize().graphicsLayer {
                        fly(Offset.Zero)
                        scaleX *= EYE / (EYE - now.height)
                        scaleY = scaleX
                        rotationX = -now.pitch
                        rotationY = now.roll + turned - AROUND * side
                        cameraDistance = EYE * unit / 72 // Android counts it in 72 pixels.
                        if (abs(rotationY) > AROUND / 2) alpha = 0f // We see the other side.
                    },
                    large = true,
                    onBoard = side == 1,
                )
            }
        }
    }
}

/** Lets some seconds pass, and tells how many of them it is by now. */
private suspend fun pass(
    seconds: Float,
    onTime: (Float) -> Unit,
) = animate(0f, seconds, animationSpec = tween((seconds * 1000).toInt(), easing = LinearEasing)) { now, _ -> onTime(now) }

/** Waits until the card may land. Tells for how many seconds it has been waiting, and gives that at the end as well. */
private suspend fun hang(
    arrival: Arrival,
    onTime: (Float) -> Unit,
): Float {
    val start = withFrameNanos { it }
    var hung = 0f
    while (!arrival.mayLand && hung < (if (arrival.own == null) Flight.HANGS else OwnEntrance.patience)) {
        withFrameNanos { hung = (it - start) / 1e9f }
        onTime(hung)
    }
    return hung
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

/** So many seconds pass until a card is gone that comes into play in its own way. */
private const val GOES = 0.2f

/** The same for one that shows its other side, and half of the way around, in degrees. */
private const val TURNS = 0.35f
private const val AROUND = 180f

/** For how many seconds a hero stays, and how many it takes until its card is back. */
private const val HERO_STAYS = 1.6f
private const val HERO_FADES = 0.45f

private const val LATE_MS = 150L

/** How many seconds it takes until the cracks in the board are dark again. */
private const val GLOWS = 2.5f

/**
 * Waits until the card has landed, and then makes its page shake and stirs up the dust. Without a landing nothing happens,
 * and if it comes into play in its own way, that does all this.
 */
suspend fun Arrival.land(
    app: App,
    index: CardIndex,
) = coroutineScope {
    if (landing == null) return@coroutineScope
    // Usually the library has loaded these before.
    launch { clouds = runCatching { app.landings.dust(index).asImageBitmap() }.getOrNull() }
    launch { if (landing == Landing.HEAVY) cracks = runCatching { app.landings.cracks(index).asImageBitmap() }.getOrNull() }
    snapshotFlow { hasLanded }.first { it }
    if (own != null) return@coroutineScope
    if (becomesHero) {
        launch {
            isHurried = false // That was about the waiting before.
            withTimeoutOrNull((HERO_STAYS * 1000).toLong()) { snapshotFlow { isHurried }.first { it } }
            pass(HERO_FADES) { hero = 1 - it / HERO_FADES }
            hero = 0f
        }
    }
    launch {
        if (landing.shake > 0) pass(landing.shakes) { pushAbout(landing.shake * (1 - it / landing.shakes)) }
        pushAbout(0f)
    }
    launch {
        if (isInTime { cracks }) pass(GLOWS) { glow = 1 - it / GLOWS }
    }
    if (isInTime { clouds }) {
        val dust = Dust(landing)
        pass(dust.lasts) { puffs = dust.at(it) }
        puffs = emptyList()
    }
}

/** Whether something is there by now, or almost. Dust that comes later than that would look odd. */
private suspend fun isInTime(what: () -> Any?): Boolean = withTimeoutOrNull(LATE_MS) { snapshotFlow(what).first { it != null } } != null

/** Loads what every landing needs, so that the first card doesn't have to do without. */
suspend fun App.prepareLandings(index: CardIndex) {
    runCatching { landings.dust(index) }
    runCatching { landings.cracks(index) }
    Landing.entries.forEach { thuds.prepare(it, index) }
}

/**
 * Gives the card its place on the board, with a shadow. If it is just arriving, that is empty until it has landed.
 *
 * @param isPortrait if this is a hero without a card around it, which has another shape
 */
fun Modifier.landingPlace(
    arrival: Arrival?,
    isPortrait: Boolean,
): Modifier {
    val lying =
        if (isPortrait) {
            Modifier
        } else {
            Modifier.drawBehind { translate(top = 2.dp.toPx()) { drawImage(shadow, dstSize = size.toIntSize(), alpha = SHADE) } }
        }
    if (arrival?.from == null) return this then lying
    return this
        .onGloballyPositioned { if (!arrival.hasLanded) arrival.to = it.place() }
        .drawBehind {
            arrival.cracks?.let { if (arrival.glow > 0) cracks(it, arrival.glow) }
            arrival.clouds?.let { dust(it, arrival.puffs) }
        }.graphicsLayer {
            val shown = arrival.shown
            alpha = (shown * 3).coerceAtMost(1f)
            // It grows out of the minion on the board. A hero is about as large as the card.
            scaleX = lerp(if (arrival.becomesHero) ALMOST else OwnEntrance.SMALL, 1f, settled(shown))
            scaleY = scaleX
            transformOrigin = with(CardBox.CARD) { TransformOrigin(-left / width, 1 + bottom / height) }
        }.then(lying)
}

private const val ALMOST = 0.85f

/** Shows the hero that somebody becomes with the card, until that is there itself. It has to be in the same place. */
@Composable
fun HeroForNow(
    arrival: Arrival?,
    index: CardIndex,
    modifier: Modifier,
) {
    if (arrival == null || !arrival.becomesHero || !arrival.hasLanded || arrival.isOver) return
    WholeCardImage(
        arrival.card,
        index,
        modifier
            .pointerInput(arrival) { detectTapGestures { arrival.skip() } }
            .graphicsLayer {
                alpha = arrival.hero
                scaleX = lerp(CLOSE, 1f, arrival.hero)
                scaleY = scaleX
            },
        large = true,
        onBoard = true,
    )
}

/** How large the hero is when it is gone. */
private const val CLOSE = 1.15f

/** From 0 to 1, but it goes a bit too far before it ends there. */
private fun settled(share: Float): Float {
    val rest = share - 1
    return 1 + rest * rest * ((OVERSHOOTS + 1) * rest + OVERSHOOTS)
}

private const val OVERSHOOTS = 1.2f

/** The middle of a card isn't the middle of its picture, because more sticks out of it at some sides. */
private fun DrawScope.middle(unit: Float): Offset = with(CardBox.CARD) { Offset(-left * unit, (bottom + height) * unit) }

/** @param cracks they are black where they don't glow */
private fun DrawScope.cracks(
    cracks: ImageBitmap,
    glow: Float,
) {
    val unit = size.width / CardBox.CARD.width
    val wide = (CRACKS * unit).roundToInt()
    val middle = middle(unit)
    drawImage(
        cracks,
        dstOffset = IntOffset((middle.x - wide * 0.52f).roundToInt(), (middle.y - wide * 0.48f).roundToInt()),
        dstSize = IntSize(wide, wide),
        alpha = glow,
        blendMode = BlendMode.Plus,
    )
}

/** @param clouds four pictures of clouds, two by two */
private fun DrawScope.dust(
    clouds: ImageBitmap,
    puffs: List<Puff>,
) {
    val unit = size.width / CardBox.CARD.width
    val middle = middle(unit)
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
