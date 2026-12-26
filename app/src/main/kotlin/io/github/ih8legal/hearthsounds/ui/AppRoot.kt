package io.github.ih8legal.hearthsounds.ui

import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.tappableElement
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.platform.LocalHearthsounds
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex

private const val FADE_MS = 220
private const val LIBRARY = "library"
private const val FULL_SCREEN = "picture/{id}/{view}"

/** The length of the day in a time such as 2026-12-24T12:00:00Z. */
private const val DAY = 10

@Composable
fun AppRoot() {
    val app = LocalContext.current.applicationContext as App
    CompositionLocalProvider(LocalHearthsounds provides app) {
        AppRootContent()
    }
}

@Composable
private fun AppRootContent() {
    val library: LibraryViewModel = viewModel()
    val state by library.index.collectAsStateWithLifecycle()
    val chosen by library.details.collectAsStateWithLifecycle()
    val opening by library.opening.collectAsStateWithLifecycle()
    val nav = rememberNavController()
    val index = (state as? IndexState.Ready)?.index
    var arrival by remember { mutableStateOf<Arrival?>(null) }
    val phone = rememberCoroutineScope().coroutineContext[MotionDurationScale]

    /** Shows a card's screen, or nothing while the list is still loading after the app was restored. */
    @Composable
    fun ForCard(
        id: String?,
        content: @Composable (CardIndex, Card) -> Unit,
    ) {
        if (index == null) return
        val card = id?.let(index::card)
        if (card != null) {
            content(index, card)
        } else {
            // A newer list came in, and the card is no longer in it.
            LaunchedEffect(id) { nav.popBackStack(LIBRARY, inclusive = false) }
        }
    }

    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        val details = chosen
        if (details == null) {
            WelcomeScreen(index, onChoose = library::showDetails)
            ButtonShade()
            return@Surface
        }
        // Nothing flies while the phone's animations are switched off.
        val slams = details && opening.slams && phone?.scaleFactor != 0f
        if (index != null && slams) {
            val app = LocalContext.current.applicationContext as App
            LaunchedEffect(index) { app.prepareLandings(index) }
        }
        NavHost(
            nav,
            startDestination = LIBRARY,
            enterTransition = { fadeIn(tween(FADE_MS)) },
            exitTransition = { fadeOut(tween(FADE_MS)) },
        ) {
            composable(LIBRARY) {
                LibraryScreen(
                    library,
                    details,
                    onCard = { card, place ->
                        // Someone can tap twice, because the library is still there while it fades out.
                        if (nav.currentDestination?.route == LIBRARY) {
                            arrival = Arrival(card, place.takeIf { slams }, waits = opening.sounds && card.entrance != null)
                            nav.navigate("card/${card.id}") { launchSingleTop = true }
                        }
                    },
                    onSettings = { nav.navigate("settings") { launchSingleTop = true } },
                    isFlying = { it.id == arrival?.takeIf(Arrival::hasLeft)?.card?.id },
                )
            }
            composable("card/{id}") { entry ->
                ForCard(entry.arguments?.getString("id")) { index, card ->
                    val own = arrival?.takeIf { it.card.id == card.id }
                    // It only arrives once, and not again when someone comes back to it.
                    DisposableEffect(own) { onDispose { if (arrival === own) arrival = null } }
                    CardScreen(
                        index,
                        card,
                        details,
                        own,
                        hasEntrance = details && opening.sounds,
                        onPicture = { nav.navigate("picture/${card.id}/${it.name}") { launchSingleTop = true } },
                        onBack = { nav.popBackStack() },
                    )
                }
            }
            composable(FULL_SCREEN) { entry ->
                ForCard(entry.arguments?.getString("id")) { index, card ->
                    val views = card.views(details)
                    val view = views.find { it.name == entry.arguments?.getString("view") }
                    ArtScreen(index, card, view ?: views.first(), onBack = { nav.popBackStack() })
                }
            }
            composable("settings") {
                SettingsScreen(
                    index?.built?.take(DAY),
                    details,
                    library::showDetails,
                    opening,
                    library::openLike,
                    onBack = { nav.popBackStack() },
                )
            }
        }
        arrival?.takeIf(Arrival::isFlying)?.let { flying -> index?.let { FlyingCard(flying, it) } }
        val screen by nav.currentBackStackEntryAsState()
        if (screen?.destination?.route != FULL_SCREEN) ButtonShade()
    }
}

/** Keeps the back, home and recents buttons readable. Phones that use gestures have none, so it isn't drawn there. */
@Composable
private fun ButtonShade() {
    val height = WindowInsets.tappableElement.asPaddingValues().calculateBottomPadding()
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.BottomCenter) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(height)
                .background(MaterialTheme.colorScheme.background.copy(alpha = 0.9f)),
        )
    }
}
