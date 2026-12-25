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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex

private const val FADE_MS = 220
private const val FULL_SCREEN = "art/{id}/{version}"

/** The length of the day in a time such as 2026-12-24T12:00:00Z. */
private const val DAY = 10

@Composable
fun AppRoot() {
    val library: LibraryViewModel = viewModel()
    val state by library.index.collectAsStateWithLifecycle()
    val chosen by library.details.collectAsStateWithLifecycle()
    val nav = rememberNavController()
    val index = (state as? IndexState.Ready)?.index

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
            LaunchedEffect(id) { nav.popBackStack("library", inclusive = false) }
        }
    }

    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        val details = chosen
        if (details == null) {
            WelcomeScreen(index, onChoose = library::showDetails)
            ButtonShade()
            return@Surface
        }
        NavHost(
            nav,
            startDestination = "library",
            enterTransition = { fadeIn(tween(FADE_MS)) },
            exitTransition = { fadeOut(tween(FADE_MS)) },
        ) {
            composable("library") {
                LibraryScreen(
                    library,
                    details,
                    onCard = { nav.navigate("card/${it.id}") { launchSingleTop = true } },
                    onAbout = { nav.navigate("about") { launchSingleTop = true } },
                )
            }
            composable("card/{id}") { entry ->
                ForCard(entry.arguments?.getString("id")) { index, card ->
                    CardScreen(
                        index,
                        card,
                        details,
                        onArt = { nav.navigate("art/${card.id}/${it.name}") { launchSingleTop = true } },
                        onBack = { nav.popBackStack() },
                    )
                }
            }
            composable(FULL_SCREEN) { entry ->
                ForCard(entry.arguments?.getString("id")) { index, card ->
                    val version = card.shownVersions().find { it.name == entry.arguments?.getString("version") }
                    ArtScreen(index, card, version ?: ArtVersion.NORMAL, onBack = { nav.popBackStack() })
                }
            }
            composable("about") {
                AboutScreen(index?.built?.take(DAY), details, library::showDetails, onBack = { nav.popBackStack() })
            }
        }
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
