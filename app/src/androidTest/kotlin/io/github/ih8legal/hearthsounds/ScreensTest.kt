package io.github.ih8legal.hearthsounds

import android.content.Context
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isEnabled
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextReplacement
import androidx.core.content.edit
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TestWatcher
import org.junit.runner.Description
import org.junit.runner.RunWith
import java.io.File

/** Walks through the app with the real card list and real downloads, and takes pictures on the way. */
@OptIn(ExperimentalTestApi::class)
@RunWith(AndroidJUnit4::class)
class ScreensTest {
    init {
        // Before the app opens, so every test starts from what a new person sees.
        InstrumentationRegistry
            .getInstrumentation()
            .targetContext
            .getSharedPreferences("library", Context.MODE_PRIVATE)
            .edit(commit = true) { clear() }
    }

    @get:Rule(order = 0)
    val compose = createAndroidComposeRule<MainActivity>()

    @get:Rule(order = 1)
    val failures =
        object : TestWatcher() {
            override fun failed(
                e: Throwable,
                description: Description,
            ) = Phone.screenshot("failed-${description.methodName}")
        }

    @After
    fun light() = Phone.shell("cmd uimode night no")

    private fun text(
        text: String,
        substring: Boolean = false,
    ): SemanticsNodeInteraction {
        compose.waitUntilAtLeastOneExists(hasText(text, substring), WAIT_MS)
        return compose.onAllNodes(hasText(text, substring)).onFirst()
    }

    private fun button(description: String): SemanticsNodeInteraction {
        compose.waitUntilAtLeastOneExists(hasContentDescription(description, substring = true), WAIT_MS)
        return compose.onAllNodes(hasContentDescription(description, substring = true)).onFirst()
    }

    /** Pictures come from the network, so give them a moment. */
    private fun shot(name: String) {
        compose.waitForIdle()
        Thread.sleep(PICTURES_MS)
        compose.waitForIdle()
        Phone.screenshot(name)
    }

    private fun scrollTo(text: String) {
        compose.onAllNodes(hasScrollToNodeAction()).onFirst().performScrollToNode(hasText(text))
    }

    private fun openCard(name: String) {
        button("change set").performClick()
        text("All cards").performClick()
        compose.onNode(hasSetTextAction()).performTextReplacement(name)
        compose.waitUntilAtLeastOneExists(hasText(name) and !hasSetTextAction(), WAIT_MS)
        compose.onAllNodes(hasText(name) and !hasSetTextAction()).onFirst().performClick()
        button("Back")
    }

    /**
     * Taps the phone's screen itself. Compose's own clicks first wait for the screen to stop
     * changing, which is only once the sound has ended.
     */
    private fun playPauseAndFinish() {
        val player = (compose.activity.application as App).player
        val row = text("Play").fetchSemanticsNode().boundsInWindow.center
        val tap = { Phone.shell("input tap ${row.x.toInt()} ${row.y.toInt()}") }
        tap()
        compose.waitUntil("the sound is a third through", WAIT_MS) { (player.playback.value?.progress ?: 0f) > 0.33f }
        Phone.screenshot("6-playing")
        tap()
        compose.waitUntil("the sound is paused", WAIT_MS) { player.playback.value?.playing == false }
        val paused = player.playback.value
        Thread.sleep(1_000)
        assertEquals(paused, player.playback.value)
        tap()
        compose.waitUntil("the sound ends by itself", WAIT_MS) { player.playback.value == null }

        // Android may clear the cache at any time. Tapping play then has to load the sound again.
        assertTrue(File(compose.activity.cacheDir, "decoded").deleteRecursively())
        tap()
        compose.waitUntil("the sound loads again and plays", WAIT_MS) { player.playback.value?.playing == true }
        compose.waitUntil("the sound ends again", WAIT_MS) { player.playback.value == null }
    }

    @Test
    fun library() {
        button("change set")
        shot("1-library")
        button("Switch to list view").performClick()
        shot("2-list")
        button("Switch to card view").performClick()
        button("change set").performClick()
        text("Choose a set")
        shot("3-sets")
        text("All cards").performClick()
        text("Rarity").performClick()
        text("Legendary").performClick()
        text("Mage").performClick()
        shot("4-filters")
    }

    @Test
    fun cardWithSounds() {
        openCard("Sea Giant")
        compose.waitUntilAtLeastOneExists(hasContentDescription("Share Play") and isEnabled(), WAIT_MS)
        shot("5-card")
        playPauseAndFinish()
        button("Share Play").performClick()
        text("Clip with art")
        shot("7-share")
    }

    @Test
    fun cardFromTheNewestSet() {
        openCard("Grafted Knight")
        compose.waitUntilAtLeastOneExists(hasContentDescription("Share Play") and isEnabled(), WAIT_MS)
        shot("13-newest-set")
    }

    @Test
    fun cardWithoutSoundsAndItsArt() {
        openCard("Ritual of Excess")
        text("No sounds for this card yet.")
        shot("8-no-sounds")
        compose.onNodeWithTag("art").performClick()
        button("Close")
        shot("9-art")
    }

    @Test
    fun hero() {
        openCard("Magni Bronzebeard")
        compose.waitUntilAtLeastOneExists(hasText("Emotes"), WAIT_MS)
        scrollTo("Emotes")
        shot("10-hero")
    }

    @Test
    fun whatAHeroSaysAboutOthers() {
        openCard("Illidan Stormrage")
        text("Emotes")
        scrollTo("Start against Jaraxxus")
        shot("14-hero-against-others")
        scrollTo("Spectral Sight")
        shot("15-hero-about-cards")
        button("Back").performClick()
        openCard("Fireball")
        text("Kael'thas")
        shot("16-heroes-about-a-card")
    }

    @Test
    fun dark() {
        Phone.shell("cmd uimode night yes")
        openCard("Sea Giant")
        compose.waitUntilAtLeastOneExists(hasContentDescription("Share Play") and isEnabled(), WAIT_MS)
        shot("11-dark-card")
        button("Back").performClick()
        compose.onNode(hasSetTextAction()).performTextReplacement("")
        button("change set").performClick()
        text("Cataclysm").performClick()
        shot("12-dark-library")
    }

    private companion object {
        const val WAIT_MS = 30_000L
        const val PICTURES_MS = 4_000L
    }
}
