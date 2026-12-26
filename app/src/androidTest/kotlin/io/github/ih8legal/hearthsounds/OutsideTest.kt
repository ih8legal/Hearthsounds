package io.github.ih8legal.hearthsounds

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Rect
import android.os.Bundle
import android.os.SystemClock
import android.provider.Settings
import android.view.accessibility.AccessibilityNodeInfo
import androidx.core.content.edit
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import kotlin.math.abs

/**
 * Uses the app from outside, like a person does. Compose's own tests stop everything that would move forever, and they
 * have a time of their own that goes much faster than the one for everything else.
 */
abstract class OutsideTest {
    protected val phone = checkNotNull(InstrumentationRegistry.getInstrumentation().uiAutomation)
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    /** How fast the phone's animations are. 0 means that they are switched off. */
    private val speedBefore = Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f)

    protected fun animations(speed: Float) = Phone.shell("settings put global animator_duration_scale $speed")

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

    /** Waits for something with this text, and gives its place on the screen. */
    protected fun place(text: String): Rect =
        Rect().also { place ->
            wait(text) { text in listOf(it.text?.toString(), it.contentDescription?.toString()) && !it.isEditable }.getBoundsInScreen(place)
        }

    /** Whether this is what somebody chose, and has the text or something with it inside. */
    private fun AccessibilityNodeInfo.isChosen(text: String) =
        (isChecked || isSelected) && find(this) { it.text?.toString() == text } != null

    protected fun isChosen(text: String) = find(phone.rootInActiveWindow) { it.isChosen(text) } != null

    protected fun tap(text: String) = place(text).let { Phone.shell("input tap ${it.centerX()} ${it.centerY()}") }

    protected fun choose(text: String) {
        tap(text)
        wait("$text, chosen,") { it.isChosen(text) }
    }

    /**
     * Opens the app like someone who wants to see all the details.
     *
     * @param slams if cards slam down on their pages, or come into play in their own way
     */
    protected fun open(
        slams: Boolean,
        use: () -> Unit,
    ) {
        context
            .getSharedPreferences("library", Context.MODE_PRIVATE)
            .edit(commit = true) {
                clear()
                putBoolean("details", true)
                putBoolean("slams", slams)
                putBoolean("entrances", false)
            }
        ActivityScenario.launch(MainActivity::class.java).use { use() }
    }

    protected fun search(card: String) {
        val name = Bundle()
        name.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, card)
        wait("The search") { it.isEditable }.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, name)
    }

    /** How much of the upper part of the screen looks different after a while, from 0 to 1. */
    protected fun change(afterMs: Long = 1_500): Float {
        fun art(): IntArray {
            val screen = checkNotNull(phone.takeScreenshot()).copy(Bitmap.Config.ARGB_8888, false)
            val height = screen.width / 2
            return IntArray(screen.width * height).also { screen.getPixels(it, 0, screen.width, 0, screen.width / 4, screen.width, height) }
        }
        val before = art()
        Thread.sleep(afterMs)
        val after = art()
        val far = before.indices.count { abs(Color.green(before[it]) - Color.green(after[it])) > 6 }
        return far.toFloat() / before.size
    }

    protected companion object {
        const val WAIT_MS = 30_000L

        /** Less than this can be the clock, or a spinning wheel. */
        const val MOVES = 0.02f
    }
}
