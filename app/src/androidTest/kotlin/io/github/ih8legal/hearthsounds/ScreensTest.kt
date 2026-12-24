package io.github.ih8legal.hearthsounds

import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isEnabled
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextReplacement
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.After
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Walks through the app with the real card list and real downloads, and takes pictures on the way. */
@OptIn(ExperimentalTestApi::class)
@RunWith(AndroidJUnit4::class)
class ScreensTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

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

    private fun openCard(name: String) {
        button("change set").performClick()
        text("All cards").performClick()
        compose.onNode(hasSetTextAction()).performTextReplacement(name)
        compose.waitUntilAtLeastOneExists(hasText(name) and !hasSetTextAction(), WAIT_MS)
        compose.onAllNodes(hasText(name) and !hasSetTextAction()).onFirst().performClick()
        text("About this card", substring = false)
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
        openCard("Ragnaros the Firelord")
        compose.waitUntilAtLeastOneExists(hasContentDescription("Share Play") and isEnabled(), WAIT_MS)
        shot("5-card")
        text("Play").performClick()
        Thread.sleep(500)
        Phone.screenshot("6-playing")
        button("Share Play").performClick()
        text("Clip with art")
        shot("7-share")
    }

    @Test
    fun hero() {
        openCard("Magni Bronzebeard")
        compose.waitUntilAtLeastOneExists(hasText("Emotes"), WAIT_MS)
        compose.onAllNodes(hasScrollToNodeAction()).onFirst().performScrollToNode(hasText("Emotes"))
        shot("8-hero")
    }

    @Test
    fun dark() {
        Phone.shell("cmd uimode night yes")
        openCard("Ragnaros the Firelord")
        compose.waitUntilAtLeastOneExists(hasContentDescription("Share Play") and isEnabled(), WAIT_MS)
        shot("9-dark-card")
    }

    private companion object {
        const val WAIT_MS = 30_000L
        const val PICTURES_MS = 4_000L
    }
}
