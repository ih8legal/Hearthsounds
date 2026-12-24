package io.github.ih8legal.hearthsounds.ui

import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex

private const val FADE_MS = 220

@Composable
fun AppRoot() {
    val library: LibraryViewModel = viewModel()
    val state by library.index.collectAsStateWithLifecycle()
    val nav = rememberNavController()
    val index = (state as? IndexState.Ready)?.index

    /** Shows a card's screen, or nothing while the list is still loading after the app was restored. */
    @Composable
    fun ForCard(
        id: String?,
        content: @Composable (CardIndex, Card) -> Unit,
    ) {
        val card = id?.let { index?.card(it) } ?: return
        content(checkNotNull(index), card)
    }

    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        NavHost(
            nav,
            startDestination = "library",
            enterTransition = { fadeIn(tween(FADE_MS)) },
            exitTransition = { fadeOut(tween(FADE_MS)) },
        ) {
            composable("library") {
                LibraryScreen(
                    library,
                    onCard = { nav.navigate("card/${it.id}") { launchSingleTop = true } },
                    onAbout = { nav.navigate("about") { launchSingleTop = true } },
                )
            }
            composable("card/{id}") { entry ->
                ForCard(entry.arguments?.getString("id")) { index, card ->
                    CardScreen(
                        index,
                        card,
                        onArt = { nav.navigate("art/${card.id}") { launchSingleTop = true } },
                        onBack = { nav.popBackStack() },
                    )
                }
            }
            composable("art/{id}") { entry ->
                ForCard(entry.arguments?.getString("id")) { index, card ->
                    ArtScreen(index.artUrl(card.id), card.name, onBack = { nav.popBackStack() })
                }
            }
            composable("about") { AboutScreen(index?.built, onBack = { nav.popBackStack() }) }
        }
    }
}
