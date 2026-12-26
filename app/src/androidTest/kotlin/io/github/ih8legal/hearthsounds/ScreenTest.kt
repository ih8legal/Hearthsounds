package io.github.ih8legal.hearthsounds

import android.app.UiAutomation
import android.content.Context
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isSelected
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextReplacement
import androidx.core.content.edit
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Rule
import org.junit.rules.TestWatcher
import org.junit.runner.Description

/**
 * Opens the app the way a new person sees it, with the real card list and real downloads.
 *
 * @param details what was chosen when the app first opened, or null if that is still to come
 * @param slams if cards slam down on their pages. That takes a while, because Compose's tests wait for the last of the dust.
 * @param entrances if cards can be heard when they open. The screen also keeps changing while something plays.
 */
@OptIn(ExperimentalTestApi::class)
abstract class ScreenTest(
    details: Boolean?,
    slams: Boolean = false,
    entrances: Boolean = false,
) {
    init {
        // Before the app opens.
        InstrumentationRegistry
            .getInstrumentation()
            .targetContext
            .getSharedPreferences("library", Context.MODE_PRIVATE)
            .edit(commit = true) {
                clear()
                if (details != null) putBoolean("details", details)
                putBoolean("slams", slams)
                putBoolean("entrances", entrances)
            }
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
    fun lightAndUpright() {
        Phone.shell("cmd uimode night no")
        Phone.turn(UiAutomation.ROTATION_UNFREEZE)
    }

    protected fun text(
        text: String,
        substring: Boolean = false,
    ): SemanticsNodeInteraction {
        compose.waitUntilAtLeastOneExists(hasText(text, substring), WAIT_MS)
        return compose.onAllNodes(hasText(text, substring)).onFirst()
    }

    protected fun button(description: String): SemanticsNodeInteraction {
        compose.waitUntilAtLeastOneExists(hasContentDescription(description, substring = true), WAIT_MS)
        return compose.onAllNodes(hasContentDescription(description, substring = true)).onFirst()
    }

    /** Pictures come from the network, so give them a moment. */
    protected fun shot(name: String) {
        // The screen only changes while a test waits for it.
        repeat(4) {
            compose.waitForIdle()
            Thread.sleep(PICTURES_MS / 4)
        }
        compose.waitForIdle()
        Phone.screenshot(name)
    }

    /** The list that is on top. The one below an open sheet can scroll as well, and so can pages, but not up and down. */
    protected fun list(): SemanticsNodeInteraction =
        compose.onAllNodes(hasScrollToNodeAction() and SemanticsMatcher.keyIsDefined(SemanticsProperties.VerticalScrollAxisRange)).onLast()

    protected fun scrollTo(text: String) {
        list().performScrollToNode(hasText(text, substring = true))
    }

    protected val isTab = SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Tab)

    protected fun waitForPage(name: String) {
        compose.waitUntilAtLeastOneExists(hasText(name) and isTab and isSelected(), WAIT_MS)
        compose.waitForIdle()
    }

    /** The pages next to this one are made ahead of time, so what is on them can be found before it has a place. */
    protected val isOnScreen = SemanticsMatcher("is on the screen") { it.layoutInfo.isPlaced && !it.boundsInRoot.isEmpty }

    protected fun chooseSet(name: String) {
        button("change set").performClick()
        text("Choose a set")
        scrollTo(name)
        text(name).performClick()
        // The pages change a moment later, together with the name at the top.
        button("$name, change set")
        compose.waitForIdle()
    }

    protected fun findCard(name: String): SemanticsNodeInteraction {
        button("All cards, change set")
        compose.onNode(hasSetTextAction()).performTextReplacement(name)
        // Whole cards have their name in the picture.
        val card = (hasText(name) or hasContentDescription(name)) and !hasSetTextAction()
        compose.waitUntilAtLeastOneExists(card, WAIT_MS)
        return compose.onAllNodes(card).onFirst()
    }

    protected fun openCard(name: String) {
        findCard(name).performClick()
        button("Back")
    }

    protected companion object {
        const val WAIT_MS = 30_000L
        const val PICTURES_MS = 4_000L
    }
}
