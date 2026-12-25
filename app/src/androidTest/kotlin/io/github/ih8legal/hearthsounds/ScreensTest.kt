package io.github.ih8legal.hearthsounds

import android.app.UiAutomation
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isEnabled
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeLeft
import androidx.compose.ui.test.swipeUp
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/** Walks through the app, and takes pictures on the way. */
@OptIn(ExperimentalTestApi::class)
@RunWith(AndroidJUnit4::class)
class ScreensTest : ScreenTest(details = false) {
    private val hasAttack = hasContentDescription("attack", substring = true) and isOnScreen

    /** The attack of each card on the screen, in reading order. */
    private fun attacks(): List<Int> =
        compose
            .onAllNodes(hasAttack)
            .fetchSemanticsNodes()
            .sortedWith(compareBy({ it.boundsInRoot.top }, { it.boundsInRoot.left }))
            .map { card -> card.config[SemanticsProperties.ContentDescription].joinToString("").filter(Char::isDigit).toInt() }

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
        text("Rarity").performScrollTo().performClick()
        text("Legendary").performClick()
        shot("4-filters")
    }

    @Test
    fun classesAndSorting() {
        chooseAllCards()
        waitForPage("All")
        compose.onNode(hasText("Mage") and isTab).performScrollTo().performClick()
        waitForPage("Mage")
        text("Mage cards", substring = true)
        shot("17-class")

        // A swipe turns the page.
        compose.onAllNodes(hasScrollToNodeAction()).onFirst().performTouchInput { swipeLeft() }
        waitForPage("Paladin")

        text("Mana: low to high").performClick()
        text("Newest first")
        shot("18-sort")
        text("Attack: high to low").performClick()
        compose.waitUntilAtLeastOneExists(hasAttack, WAIT_MS)
        shot("19-by-attack")
        val attacks = attacks()
        assertTrue(attacks.toString(), attacks.size > 3 && attacks.first() > 6)
        assertEquals(attacks.sortedDescending(), attacks)

        // The page and the order are still there after a look at a card.
        compose.onAllNodes(hasAttack).onFirst().performClick()
        button("Back").performClick()
        waitForPage("Paladin")
        assertEquals(attacks, attacks())
    }

    @Test
    fun aCardThatIsInAnotherClass() {
        chooseAllCards()
        waitForPage("All")
        compose.onNode(hasText("Druid") and isTab).performScrollTo().performClick()
        waitForPage("Druid")
        compose.onNode(hasSetTextAction()).performTextReplacement("Fireball")
        text("No Druid cards match")
        shot("23-another-class")
        compose.onNode(hasText("Look in all classes") and isOnScreen).performClick()
        waitForPage("All")
        compose.onNode(hasText("Fireball") and !hasSetTextAction() and isOnScreen).assertExists()
    }

    @Test
    fun aSetWithOneClassAndTheNotice() {
        button("change set").performClick()
        text("Choose a set")
        scrollTo("Path of Arthas")
        text("Path of Arthas").performClick()
        button("Path of Arthas, change set")
        compose.waitForIdle()
        compose.onNode(isTab).assertDoesNotExist()
        text("Death Knight")
        scrollTo("Unofficial fan app")
        compose.onAllNodes(hasScrollToNodeAction()).onLast().performTouchInput { swipeUp() }
        shot("20-notice")
        button("Settings").performClick()
        text("trademarks", substring = true)
        shot("21-settings")
    }

    @Test
    fun onItsSide() {
        waitForPage("All")
        Phone.turn(UiAutomation.ROTATION_FREEZE_90)
        Thread.sleep(PICTURES_MS)
        waitForPage("All")
        shot("22-on-its-side")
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
        compose.onNodeWithTag("picture").performClick()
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
}
