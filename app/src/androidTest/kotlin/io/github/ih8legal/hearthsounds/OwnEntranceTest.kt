package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Rect
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.ih8legal.hearthsounds.ui.OwnEntrance
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** The best minions come into play in their own way, and some cards turn into a hero first. */
@RunWith(AndroidJUnit4::class)
class OwnEntranceTest : OutsideTest() {
    /** Taps a card in the library, and puts what is on the screen in the seconds after that next to each other. */
    private fun film(
        card: String,
        name: String,
        lastsMs: Long,
    ) {
        search(card)
        place(card)
        Thread.sleep(PICTURES_MS)
        tap(card)
        val sheet = Bitmap.createBitmap(COLUMNS * WIDTH, ROWS * HEIGHT, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(sheet)
        val start = SystemClock.uptimeMillis()
        for (i in 0 until COLUMNS * ROWS) {
            Thread.sleep((start + lastsMs * i / (COLUMNS * ROWS) - SystemClock.uptimeMillis()).coerceAtLeast(0))
            val screen = checkNotNull(phone.takeScreenshot()).copy(Bitmap.Config.ARGB_8888, false)
            val (left, top) = i % COLUMNS * WIDTH to i / COLUMNS * HEIGHT
            canvas.drawBitmap(screen, Rect(0, 0, screen.width, screen.width * HEIGHT / WIDTH), Rect(left, top, left + WIDTH, top + HEIGHT), null)
        }
        Phone.save(sheet, "$name-large")
    }

    /** Only once nothing covers the card any longer, a swipe goes to its next view. */
    private fun assertThatItIsOver() {
        val end = SystemClock.uptimeMillis() + WAIT_MS
        while (!isChosen("Golden card") && SystemClock.uptimeMillis() < end) {
            Phone.shell("input swipe 900 500 200 500 200")
            Thread.sleep(1_000)
        }
        assertTrue(isChosen("Golden card"))
    }

    @Test
    fun aLegendaryMinionComesIntoPlayInItsOwnWay() {
        animations(1f)
        OwnEntrance.patience = 90f
        open(slams = true) {
            film("King Plush", "54-own-entrance", lastsMs = 10_000)
            assertThatItIsOver()
        }
    }

    @Test
    fun aCardTurnsIntoItsHeroFirst() {
        animations(1f)
        open(slams = true) {
            film("Lord Jaraxxus", "55-hero", lastsMs = 5_000)
            assertThatItIsOver()
        }
    }

    @Test
    fun withoutAnimationsTheCardIsJustThere() {
        animations(0f)
        open(slams = true) {
            search("King Plush")
            tap("King Plush")
            place("Back")
            Thread.sleep(PICTURES_MS)
            assertFalse("nothing moves", change() > MOVES)
            assertThatItIsOver()
        }
    }

    private companion object {
        const val PICTURES_MS = 4_000L
        const val COLUMNS = 6
        const val ROWS = 3
        const val WIDTH = 300
        const val HEIGHT = 345
    }
}
