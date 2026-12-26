package io.github.ih8legal.hearthsounds

import android.content.Context
import android.os.Bundle
import android.os.SystemClock
import android.view.accessibility.AccessibilityNodeInfo
import androidx.core.content.edit
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.data.ALL_CARDS
import org.junit.Test
import org.junit.runner.RunWith

/** Scratch: how often Android has an old idea of what is on the screen. */
@RunWith(AndroidJUnit4::class)
class FindTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val phone = InstrumentationRegistry.getInstrumentation().uiAutomation

    private fun find(
        node: AccessibilityNodeInfo?,
        again: Boolean,
        fits: (AccessibilityNodeInfo) -> Boolean,
    ): AccessibilityNodeInfo? {
        if (node == null || (again && !node.refresh())) return null
        if (fits(node)) return node
        return (0 until node.childCount).firstNotNullOfOrNull { find(node.getChild(it), again, fits) }
    }

    private fun wait(
        most: Long,
        fits: (AccessibilityNodeInfo) -> Boolean,
    ): AccessibilityNodeInfo? {
        val end = SystemClock.uptimeMillis() + most
        while (SystemClock.uptimeMillis() < end) {
            find(phone.rootInActiveWindow, false, fits)?.let { return it }
            Thread.sleep(250)
        }
        return null
    }

    @Test
    fun howOften() {
        var missed = 0
        var old = 0
        val took = mutableListOf<Long>()
        repeat(60) {
            context.getSharedPreferences("library", Context.MODE_PRIVATE).edit(commit = true) {
                clear()
                putBoolean("details", true)
                putBoolean("entrances", false)
                putString("set", ALL_CARDS)
            }
            ActivityScenario.launch(MainActivity::class.java).use {
                val name = Bundle()
                name.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, "Loatheb")
                checkNotNull(wait(30_000) { it.isEditable }).performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, name)
                val from = SystemClock.uptimeMillis()
                val card = { node: AccessibilityNodeInfo -> "Loatheb" in listOf(node.text?.toString(), node.contentDescription?.toString()) && !node.isEditable }
                if (wait(8_000, card) == null) {
                    missed++
                    if (find(phone.rootInActiveWindow, true, card) != null) old++
                    Phone.screenshot("90-missed-$it")
                } else {
                    took += SystemClock.uptimeMillis() - from
                }
            }
        }
        Phone.report("Missed $missed of 60, and $old of those were there when asked again. The others took ${took.sorted()}")
    }
}
