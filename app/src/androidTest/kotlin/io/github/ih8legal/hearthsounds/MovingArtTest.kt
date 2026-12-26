package io.github.ih8legal.hearthsounds

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Rect
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.provider.Settings
import android.view.accessibility.AccessibilityNodeInfo
import androidx.core.content.edit
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.SdkSuppress
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import kotlin.math.abs

/** Uses the app from outside, like a person does. Compose's own tests stop everything that would move forever. */
@RunWith(AndroidJUnit4::class)
class MovingArtTest {
    private val phone = InstrumentationRegistry.getInstrumentation().uiAutomation
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    /** How fast the phone's animations are. 0 means that they are switched off. */
    private val speedBefore = Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f)

    private fun animations(speed: Float) = Phone.shell("settings put global animator_duration_scale $speed")

    @After
    fun tidy() = animations(speedBefore)

    /**
     * Android remembers what it was told about the screen, and what changes just then can be missed for good. So every
     * node is asked again.
     */
    private fun find(
        node: AccessibilityNodeInfo?,
        fits: (AccessibilityNodeInfo) -> Boolean,
    ): AccessibilityNodeInfo? {
        if (node == null || !node.refresh()) return null
        if (fits(node)) return node
        return (0 until node.childCount).firstNotNullOfOrNull { find(node.getChild(it), fits) }
    }

    private fun wait(
        what: String,
        fits: (AccessibilityNodeInfo) -> Boolean,
    ): AccessibilityNodeInfo {
        val end = SystemClock.uptimeMillis() + WAIT_MS
        while (SystemClock.uptimeMillis() < end) {
            find(phone.rootInActiveWindow, fits)?.let { return it }
            Thread.sleep(250)
        }
        val texts = mutableListOf<CharSequence>()
        find(phone.rootInActiveWindow) { node ->
            listOfNotNull(node.text, node.contentDescription).forEach(texts::add)
            false
        }
        Phone.screenshot("failed-to-find")
        throw AssertionError("$what isn't on the screen, but $texts")
    }

    private fun tap(text: String) {
        val place = Rect()
        wait(text) { text in listOf(it.text?.toString(), it.contentDescription?.toString()) && !it.isEditable }.getBoundsInScreen(place)
        Phone.shell("input tap ${place.centerX()} ${place.centerY()}")
    }

    /** How much of the picture looks different after a while, from 0 to 1. */
    private fun change(): Float {
        fun art(): IntArray {
            val screen = checkNotNull(phone.takeScreenshot()).copy(Bitmap.Config.ARGB_8888, false)
            val height = screen.width / 2
            return IntArray(screen.width * height).also { screen.getPixels(it, 0, screen.width, 0, screen.width / 4, screen.width, height) }
        }
        val before = art()
        Thread.sleep(1_500)
        val after = art()
        val far = before.indices.count { abs(Color.green(before[it]) - Color.green(after[it])) > 6 }
        return far.toFloat() / before.size
    }

    /** Opens a card the way a new person who wants to see everything finds it. */
    private fun open(
        card: String,
        view: String,
        look: () -> Unit,
    ) {
        context
            .getSharedPreferences("library", Context.MODE_PRIVATE)
            .edit(commit = true) {
                clear()
                putBoolean("details", true)
                putBoolean("slams", false) // A card that is still in the air gets every tap.
                putBoolean("entrances", false)
            }
        ActivityScenario.launch(MainActivity::class.java).use {
            val name = Bundle()
            name.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, card)
            wait("The search") { it.isEditable }.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, name)
            tap(card)
            tap(view)
            wait("The chosen view") { button ->
                (button.isChecked || button.isSelected) && find(button) { it.text?.toString() == view } != null
            }
            Thread.sleep(PICTURES_MS)
            look()
        }
    }

    /** How much of the picture changes once it moves. An emulator needs a while for the first one of a diamond card. */
    private fun changeOnceItMoves(): Float {
        val end = SystemClock.uptimeMillis() + WAIT_MS
        var change = change()
        while (change <= MOVES && SystemClock.uptimeMillis() < end) change = change()
        return change
    }

    /** It should notice a change of this setting while it is open. */
    private fun moveUnlessAnimationsAreOff(
        what: String,
        shot: String,
    ) {
        animations(1f)
        val before = changeOnceItMoves()
        animations(0f)
        Thread.sleep(1_000)
        val still = change()
        animations(1f)
        val after = changeOnceItMoves()
        Phone.screenshot(shot)
        val changes = listOf(before, still, after)
        Phone.report("Of $what, ${changes.map { "${(it * 100).toInt()} %" }} changed with, without and with animations")
        assertTrue("$changes", before > MOVES && after > MOVES)
        assertEquals(0f, still, 0f)
    }

    @Test
    @SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
    fun goldenCardsMoveUnlessThePhonesAnimationsAreOff() =
        open("Dark Deacon", "Golden card") {
            moveUnlessAnimationsAreOff("a golden card", "36-moving")
        }

    @Test
    fun diamondCardsMoveUnlessThePhonesAnimationsAreOff() =
        open("Loatheb", "Diamond card") {
            moveUnlessAnimationsAreOff("a diamond card", "44-moving-diamond-card")
        }

    private companion object {
        const val WAIT_MS = 30_000L
        const val PICTURES_MS = 6_000L

        /** Less than this can be the clock, or a spinning wheel. */
        const val MOVES = 0.02f
    }
}
