package io.github.ih8legal.hearthsounds

import android.os.Build
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isSelected
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeLeft
import androidx.compose.ui.test.swipeRight
import androidx.compose.ui.unit.height
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.SdkSuppress
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** What the app asks when it opens for the first time. */
@OptIn(ExperimentalTestApi::class)
@RunWith(AndroidJUnit4::class)
class FirstStartTest : ScreenTest(details = null) {
    @Test
    fun artOnly() {
        text("What do you want to see?")
        shot("24-first-start")
        text("Art only").performClick()
        openCard("Dark Deacon")
        compose.onNode(hasText("Golden card")).assertDoesNotExist()
        compose.onNode(hasText("Battlecry", substring = true)).assertDoesNotExist()
        text("Minion, 3 mana")
    }

    @Test
    fun allTheDetailsAreAskedForOnce() {
        text("All the details").performClick()
        button("change set")
        compose.activityRule.scenario.recreate()
        button("change set")
        compose.onNode(hasText("Art only")).assertDoesNotExist()

        // Another choice counts at once.
        openCard("Dark Deacon")
        text("Battlecry", substring = true)
        button("Back").performClick()
        button("Settings").performClick()
        text("All the details").assertIsSelected()
        shot("25-settings")
        text("Art only").performClick()
        compose.waitUntilAtLeastOneExists(hasText("Art only") and isSelected(), WAIT_MS)
        button("Back").performClick()
        openCard("Dark Deacon")
        compose.onNode(hasText("Battlecry", substring = true)).assertDoesNotExist()
    }
}

/** The app with whole cards. */
@OptIn(ExperimentalTestApi::class)
@RunWith(AndroidJUnit4::class)
class DetailsTest : ScreenTest(details = true) {
    private fun choose(
        view: String,
        moves: Boolean = true,
    ) {
        text(view).performScrollTo().performClick()
        waitFor(view, moves)
    }

    private fun waitFor(
        view: String,
        moves: Boolean,
    ) {
        compose.waitUntilAtLeastOneExists(hasText(view) and isSelected(), WAIT_MS)
        compose.waitUntil("the picture is loaded", WAIT_MS) {
            compose.onAllNodesWithTag("loading art", useUnmergedTree = true).fetchSemanticsNodes().isEmpty()
        }
        compose.waitForIdle()
        val pictures = compose.onAllNodesWithTag("moving art", useUnmergedTree = true)
        assertEquals(if (moves) 1 else 0, pictures.fetchSemanticsNodes().size)
    }

    @Test
    fun library() {
        button("change set")
        shot("26-whole-cards")
        button("Switch to list view").performClick()
        findCard("Dark Deacon")
        compose.waitUntilAtLeastOneExists(hasText("Battlecry", substring = true) and isOnScreen, WAIT_MS)
        shot("27-details-list")
    }

    @Test
    @SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
    fun aCardInAllItsVersions() {
        openCard("Dark Deacon")
        text("Battlecry", substring = true)
        text("Card").assertIsSelected()
        shot("28-whole-card")
        choose("Golden card")
        shot("29-golden-card")
        compose.onNodeWithTag("picture").performClick()
        button("Close")
        compose.waitUntilAtLeastOneExists(hasContentDescription("Dark Deacon"), WAIT_MS)
        shot("30-golden-card-full-screen")
        button("Close").performClick()
        text("Golden card").assertIsSelected()
        choose("Art", moves = false)
        shot("31-normal-art")
        choose("Golden art")
        choose("Signature art")
        shot("32-signature-art")
        choose("Card", moves = false)
        compose.onNodeWithTag("picture").performClick()
        button("Close")
        shot("37-card-full-screen")
    }

    @Test
    @SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
    fun aSwipeOnTheCardGoesToTheNextView() {
        openCard("Dark Deacon")
        val picture = compose.onNodeWithTag("picture")
        val card = picture.getUnclippedBoundsInRoot().height
        picture.performTouchInput { swipeLeft() }
        waitFor("Golden card", moves = true)
        picture.performTouchInput { swipeLeft() }
        waitFor("Art", moves = false)
        assertTrue(picture.getUnclippedBoundsInRoot().height < card)
        // The last button only comes into view when its picture does.
        picture.performTouchInput { swipeLeft() }
        waitFor("Golden art", moves = true)
        picture.performTouchInput { swipeLeft() }
        waitFor("Signature art", moves = true)
        compose.onNode(hasText("Signature art")).assertIsDisplayed()
        assertTrue(picture.getUnclippedBoundsInRoot().height > card)
        repeat(4) { picture.performTouchInput { swipeRight() } }
        waitFor("Card", moves = false)
        assertEquals(card, picture.getUnclippedBoundsInRoot().height)
    }

    @Test
    fun aDiamondCard() {
        openCard("Ranger General Sylvanas")
        choose("Diamond card")
        shot("42-diamond-card")
        compose.onNodeWithTag("picture").performClick()
        button("Close")
        compose.waitUntilAtLeastOneExists(hasTestTag("moving art"), WAIT_MS)
        shot("43-diamond-card-full-screen")
        button("Close").performClick()
        text("Diamond card").assertIsSelected()
        choose("Card", moves = false)
    }

    @Test
    fun cardsWithOtherNumbers() {
        openCard("Deathstalker Rexxar")
        button("5 armor")
        shot("33-hero-card")
        choose("Hero", moves = false)
        shot("51-hero-on-the-board")
        compose.onNodeWithTag("picture").performClick()
        button("Close").performClick()
        text("Hero").assertIsSelected()
        button("Back").performClick()
        openCard("Grotesque Runeblade")
        button("2 durability")
        scrollTo("Runes")
        text("1 Blood, 1 Unholy")
        button("Back").performClick()
        // Hero skins only have a frame around their picture.
        openCard("Magni Bronzebeard")
        text("Golden art")
        compose.onNode(hasText("Golden card")).assertDoesNotExist()
        compose.onNode(hasText("Hero")).assertDoesNotExist()
        shot("38-hero-skin")
    }

    @Test
    @SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
    fun dark() {
        Phone.shell("cmd uimode night yes")
        button("change set")
        shot("39-dark-whole-cards")
        openCard("Dark Deacon")
        choose("Golden card")
        shot("34-dark-golden-card")
    }
}
