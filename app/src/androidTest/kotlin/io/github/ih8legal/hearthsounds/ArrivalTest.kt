package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Rect
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Test
import org.junit.runner.RunWith

/** Cards on their way from the library to their pages. */
@RunWith(AndroidJUnit4::class)
class ArrivalTest : ScreenTest(details = true, slams = true) {
    /** Puts the screen at some moments after a card was tapped next to each other. */
    private fun film(
        card: String,
        name: String,
    ) {
        // The first time gets everything on the phone.
        openCard(card)
        shot("$name-page")
        button("Back").performClick()
        val tile = findCard(card)
        compose.waitForIdle()
        Thread.sleep(PICTURES_MS / 2)

        val phone = InstrumentationRegistry.getInstrumentation().uiAutomation
        val sheet = Bitmap.createBitmap(COLUMNS * WIDTH, (MOMENTS.size + COLUMNS - 1) / COLUMNS * HEIGHT, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(sheet)
        compose.mainClock.autoAdvance = false
        tile.performClick()
        var now = 0L
        for ((i, moment) in MOMENTS.withIndex()) {
            compose.mainClock.advanceTimeBy(moment - now)
            now = moment
            Thread.sleep(150) // Until that is on the screen.
            val picture = checkNotNull(phone.takeScreenshot()).copy(Bitmap.Config.ARGB_8888, false)
            val (left, top) = i % COLUMNS * WIDTH to i / COLUMNS * HEIGHT
            canvas.drawBitmap(picture, null, Rect(left, top, left + WIDTH, top + HEIGHT), null)
            if (moment == FLIES) compose.onNode(hasTestTag("flying card")).assertExists()
            if (moment > LANDS) compose.onNode(hasTestTag("flying card")).assertDoesNotExist()
        }
        compose.mainClock.autoAdvance = true
        Phone.save(sheet, "$name-large")
    }

    @Test
    fun anExpensiveCardLandsHard() = film("Ragnaros, Lightlord", "47-heavy-landing")

    @Test
    fun aCheapCardLandsLightly() = film("Leper Gnome", "48-light-landing")

    @Test
    fun aCardInBetweenAtNight() {
        Phone.shell("cmd uimode night yes")
        film("Loatheb", "49-medium-landing")
    }

    private companion object {
        const val COLUMNS = 8
        const val WIDTH = 300
        const val HEIGHT = 667
        const val FLIES = 304L

        /** Its page has to be there before it can start, and the flight takes a bit more than half a second. */
        const val LANDS = 650L

        /** In milliseconds. */
        val MOMENTS = listOf(32L, 112L, 208L, FLIES, 368L, 416L, 464L, 496L, 528L, 560L, 592L, 624L, 704L, 864L, 1_104L, 1_600L)
    }
}
