package io.github.ih8legal.hearthsounds

import android.app.UiAutomation
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Rect
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performImeAction
import androidx.compose.ui.test.performTextReplacement
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Test
import org.junit.runner.RunWith

/** Scratch: a landing on a phone that lies on its side, in a language that goes from left to right and in one that doesn't. */
@RunWith(AndroidJUnit4::class)
class RightToLeftTest : ScreenTest(details = true, slams = true) {
    @After
    fun tidy() = Phone.shell("cmd locale set-app-locales io.github.ih8legal.hearthsounds --user 0 --locales en")

    private fun film(
        language: String,
        name: String,
    ) {
        Phone.shell("cmd locale set-app-locales io.github.ih8legal.hearthsounds --user 0 --locales $language")
        Thread.sleep(2_000)
        Phone.turn(UiAutomation.ROTATION_FREEZE_90)
        Thread.sleep(2_000)
        button("change set")
        // The keyboard would leave no room for any cards.
        chooseAllCards()
        compose.onNode(hasSetTextAction()).performTextReplacement("Loatheb")
        compose.onNode(hasSetTextAction()).performImeAction()
        Thread.sleep(1_000)
        val card = hasContentDescription("Loatheb")
        compose.waitUntil(WAIT_MS) { compose.onAllNodes(card).fetchSemanticsNodes().isNotEmpty() }
        compose.onAllNodes(card).onFirst().performClick()
        button("Back")
        shot("$name-page")
        button("Back").performClick()
        button("change set")
        val tile = compose.onAllNodes(card).onFirst()
        compose.waitForIdle()
        Thread.sleep(2_000)
        val phone = InstrumentationRegistry.getInstrumentation().uiAutomation
        val sheet = Bitmap.createBitmap(4 * 600, 4 * 270, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(sheet)
        compose.mainClock.autoAdvance = false
        tile.performClick()
        var before = 0L
        listOf(48L, 144L, 240L, 336L, 400L, 448L, 480L, 512L, 528L, 544L, 560L, 576L, 592L, 608L, 624L, 640L).forEachIndexed { i, moment ->
            compose.mainClock.advanceTimeBy(moment - before)
            before = moment
            Thread.sleep(200)
            val picture = checkNotNull(phone.takeScreenshot()).copy(Bitmap.Config.ARGB_8888, false)
            val (left, top) = i % 4 * 600 to i / 4 * 270
            canvas.drawBitmap(picture, null, Rect(left, top, left + 600, top + 270), null)
        }
        compose.mainClock.autoAdvance = true
        Phone.save(sheet, "$name-large")
    }

    @Test
    fun leftToRight() = film("en", "70-left-to-right")

    @Test
    fun rightToLeft() = film("ar", "71-right-to-left")
}
