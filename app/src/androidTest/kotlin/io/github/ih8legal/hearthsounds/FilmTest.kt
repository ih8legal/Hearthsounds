package io.github.ih8legal.hearthsounds

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect
import android.os.Bundle
import android.os.SystemClock
import android.provider.Settings
import android.view.accessibility.AccessibilityNodeInfo
import androidx.core.content.edit
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Test
import org.junit.runner.RunWith

/** Scratch: films how cards come into play, at their real speed. */
@RunWith(AndroidJUnit4::class)
class FilmTest {
    private val phone = InstrumentationRegistry.getInstrumentation().uiAutomation
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val speedBefore = Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f)

    private fun animations(speed: Float) = Phone.shell("settings put global animator_duration_scale $speed")

    @After
    fun tidy() = animations(speedBefore)

    private fun find(
        node: AccessibilityNodeInfo?,
        fits: (AccessibilityNodeInfo) -> Boolean,
    ): AccessibilityNodeInfo? {
        if (node == null || !node.refresh()) return null
        if (fits(node)) return node
        return (0 until node.childCount).firstNotNullOfOrNull { find(node.getChild(it), fits) }
    }

    private fun wait(fits: (AccessibilityNodeInfo) -> Boolean): AccessibilityNodeInfo {
        val end = SystemClock.uptimeMillis() + 40_000
        while (SystemClock.uptimeMillis() < end) {
            find(phone.rootInActiveWindow, fits)?.let { return it }
            Thread.sleep(200)
        }
        Phone.screenshot("failed-to-find")
        throw AssertionError("not found")
    }

    private fun AccessibilityNodeInfo.says(text: String) = text in listOf(this.text?.toString(), contentDescription?.toString()) && !isEditable

    private fun tap(text: String) {
        val place = Rect()
        wait { it.says(text) }.getBoundsInScreen(place)
        Phone.shell("input tap ${place.centerX()} ${place.centerY()}")
    }

    private fun film(names: List<String>, sheet: String, seconds: Int = 30) {
        context.getSharedPreferences("library", Context.MODE_PRIVATE).edit(commit = true) {
            clear()
            putBoolean("details", true)
        }
        animations(1f)
        io.github.ih8legal.hearthsounds.ui.OwnEntrance.patience = 90f
        val rows = mutableListOf<Pair<String, List<Pair<Long, Bitmap>>>>()
        ActivityScenario.launch(MainActivity::class.java).use {
            for (name in names) {
                val typed = Bundle()
                typed.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, name)
                wait { it.isEditable }.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, typed)
                wait { it.says(name) }
                Thread.sleep(3_500)
                tap(name)
                val start = SystemClock.uptimeMillis()
                val frames = mutableListOf<Pair<Long, Bitmap>>()
                while (SystemClock.uptimeMillis() - start < seconds * 1000L) {
                    val now = SystemClock.uptimeMillis() - start
                    val whole = phone.takeScreenshot()?.copy(Bitmap.Config.ARGB_8888, false) ?: continue
                    val high = (whole.width / 0.87f).toInt()
                    frames += now to Bitmap.createScaledBitmap(Bitmap.createBitmap(whole, 0, 0, whole.width, high), 200, 230, true)
                    whole.recycle()
                    Thread.sleep(60)
                }
                rows += name to frames
                Phone.report("$name: ${frames.size} pictures in $seconds s, ${Moves.lines.joinToString(" | ")}")
                Moves.lines.clear()
                Phone.screenshot("${sheet}-after-${rows.size}")
                Phone.shell("input keyevent 4")
            }
        }
        val across = 15
        val high = 230 * 2 + 4
        val out = Bitmap.createBitmap(200 * across, high * rows.size, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        val paint = Paint().apply { color = Color.WHITE; textSize = 22f; setShadowLayer(3f, 0f, 0f, Color.BLACK) }
        for ((r, row) in rows.withIndex()) {
            val (name, frames) = row
            for (i in 0 until across * 2) {
                val (time, picture) = frames[(i * (frames.size - 1)) / (across * 2 - 1)]
                val (x, y) = (i % across) * 200f to r * high + (i / across) * 230f
                canvas.drawBitmap(picture, x, y, null)
                canvas.drawText("%.1f".format(time / 1000f) + if (i == 0) " $name" else "", x + 4, y + 226, paint)
            }
        }
        Phone.save(out, "$sheet-large")
    }

    @Test
    fun one() = film(listOf("King Plush", "Oondasta"), "film-1", 34)

    @Test
    fun two() = film(listOf("Lord Jaraxxus", "Frost Lich Jaina"), "film-2", 12)
}
