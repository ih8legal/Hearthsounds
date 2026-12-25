package io.github.ih8legal.hearthsounds

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Rect
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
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
@SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
class FilmTest {
    private val phone = InstrumentationRegistry.getInstrumentation().uiAutomation

    private fun animations(on: Boolean) = Phone.shell("settings put global animator_duration_scale ${if (on) 1 else 0}")

    /** CI's emulator has them off. */
    @After
    fun tidy() = animations(false)

    private fun find(
        node: AccessibilityNodeInfo?,
        fits: (AccessibilityNodeInfo) -> Boolean,
    ): AccessibilityNodeInfo? {
        if (node == null || fits(node)) return node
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
        throw AssertionError("$what isn't on the screen, but $texts")
    }

    private fun tap(text: String) {
        val place = Rect()
        wait(text) { it.text?.toString() == text && !it.isEditable }.getBoundsInScreen(place)
        Phone.shell("input tap ${place.centerX()} ${place.centerY()}")
    }

    /** How much of the art looks different after a while, from 0 to 1. */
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

    private fun startOver() =
        InstrumentationRegistry
            .getInstrumentation()
            .targetContext
            .getSharedPreferences("library", Context.MODE_PRIVATE)
            .edit(commit = true) { clear() }

    private fun search(text: String) {
        val name = Bundle()
        name.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        wait("The search") { it.isEditable }.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, name)
    }

    @Test
    fun film() {
        animations(true)
        Phone.shell("mkdir -p /sdcard/Download/shots")
        // Once without filming, so everything is on the phone.
        startOver()
        ActivityScenario.launch(MainActivity::class.java).use {
            Thread.sleep(6_000)
            tap("All the details")
            Thread.sleep(5_000)
            search("Dark Deacon")
            Thread.sleep(3_000)
            tap("Dark Deacon")
            tap("Golden")
            Thread.sleep(7_000)
            tap("Signature")
            Thread.sleep(7_000)
        }
        startOver()
        ActivityScenario.launch(MainActivity::class.java).use {
            wait("The question") { it.text?.toString() == "All the details" }
            Thread.sleep(3_000)
            val film = Thread { Phone.shell("screenrecord --time-limit 36 --size 540x1200 --bit-rate 3000000 /sdcard/Download/shots/film.mp4") }
            film.start()
            Thread.sleep(3_500)
            tap("All the details")
            Thread.sleep(3_500)
            search("Dark Deacon")
            Thread.sleep(2_000)
            tap("Dark Deacon")
            Thread.sleep(2_500)
            tap("Golden")
            Thread.sleep(6_500)
            tap("Signature")
            Thread.sleep(6_500)
            Phone.shell("input tap 270 200")
            film.join()
        }
    }

    private companion object {
        const val WAIT_MS = 30_000L
        const val PICTURES_MS = 6_000L
    }
}
