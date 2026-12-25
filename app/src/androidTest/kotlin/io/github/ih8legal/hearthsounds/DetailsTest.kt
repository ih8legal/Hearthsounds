package io.github.ih8legal.hearthsounds

import android.os.Build
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isSelected
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.SdkSuppress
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
        compose.onNode(hasText("Golden")).assertDoesNotExist()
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
        button("About").performClick()
        text("All the details").assertIsSelected()
        shot("25-about")
        text("Art only").performClick()
        compose.waitUntilAtLeastOneExists(hasText("Art only") and isSelected(), WAIT_MS)
        button("Back").performClick()
        openCard("Dark Deacon")
        compose.onNode(hasText("Battlecry", substring = true)).assertDoesNotExist()
    }
}

/** The app with all the details. */
@OptIn(ExperimentalTestApi::class)
@RunWith(AndroidJUnit4::class)
class DetailsTest : ScreenTest(details = true) {
    private fun choose(version: String) {
        text(version).performClick()
        compose.waitUntilAtLeastOneExists(hasText(version) and isSelected(), WAIT_MS)
        compose.waitUntil("the art is loaded", WAIT_MS) {
            compose.onAllNodesWithTag("loading art", useUnmergedTree = true).fetchSemanticsNodes().isEmpty()
        }
        compose.onNodeWithTag("moving art", useUnmergedTree = true).assertExists()
    }

    @Test
    fun library() {
        compose.waitUntilAtLeastOneExists(hasContentDescription("health", substring = true) and isOnScreen, WAIT_MS)
        shot("26-details")
        button("Switch to list view").performClick()
        compose.waitUntilAtLeastOneExists(hasText("Battlecry", substring = true) and isOnScreen, WAIT_MS)
        shot("27-details-list")
    }

    @Test
    @SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
    fun aCardInAllItsVersions() {
        openCard("Dark Deacon")
        text("Battlecry", substring = true)
        text("Normal").assertIsSelected()
        shot("28-normal")
        choose("Golden")
        shot("29-golden")
        choose("Signature")
        shot("30-signature")
        compose.onNodeWithTag("art").performClick()
        button("Close")
        compose.waitUntilAtLeastOneExists(hasContentDescription("Dark Deacon"), WAIT_MS)
        shot("31-signature-full-screen")
        button("Close").performClick()
        text("Signature").assertIsSelected()
    }

    @Test
    fun cardsWithOtherNumbers() {
        openCard("Deathstalker Rexxar")
        button("5 armor")
        shot("32-hero-card")
        button("Back").performClick()
        openCard("Grotesque Runeblade")
        button("2 durability")
        scrollTo("Runes")
        text("1 Blood, 1 Unholy")
        shot("33-weapon")
    }

    @Test
    @SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
    fun dark() {
        Phone.shell("cmd uimode night yes")
        openCard("Dark Deacon")
        choose("Golden")
        shot("34-dark-details")
    }
}
