package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Rect
import android.os.SystemClock
import androidx.core.graphics.createBitmap
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.ih8legal.hearthsounds.ui.OwnEntrance
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import kotlin.math.abs

/** The best minions come into play in their own way, and some cards turn into a hero first. */
@RunWith(AndroidJUnit4::class)
class OwnEntranceTest : OutsideTest() {
    /** Taps a card in the library, and puts what happens then next to each other, until nothing changes any longer. */
    private fun film(
        card: String,
        name: String,
    ) {
        search(card)
        place(card)
        Thread.sleep(PICTURES_MS)
        tap(card)
        val pictures = ArrayDeque<Bitmap>()
        val end = SystemClock.uptimeMillis() + FILM_MS
        var changed = SystemClock.uptimeMillis()
        while (SystemClock.uptimeMillis() < end && (pictures.size < 2 || SystemClock.uptimeMillis() - changed < STILL_MS)) {
            val screen = checkNotNull(phone.takeScreenshot()).copy(Bitmap.Config.ARGB_8888, false)
            val picture = createBitmap(WIDTH, HEIGHT)
            Canvas(picture).drawBitmap(screen, Rect(0, 0, screen.width, screen.width * HEIGHT / WIDTH), Rect(0, 0, WIDTH, HEIGHT), null)
            if (pictures.isNotEmpty() && picture.isLike(pictures.last())) continue
            // While it is loading, the card hangs in the air. Only what comes after that is worth a look.
            if (pictures.size == COLUMNS * ROWS) pictures.removeFirst()
            pictures += picture
            changed = SystemClock.uptimeMillis()
        }
        val sheet = createBitmap(COLUMNS * WIDTH, ROWS * HEIGHT)
        pictures.forEachIndexed { i, picture ->
            Canvas(sheet).drawBitmap(picture, (i % COLUMNS * WIDTH).toFloat(), (i / COLUMNS * HEIGHT).toFloat(), null)
        }
        Phone.save(sheet, "$name-large")
    }

    /** The clock at the top of the screen may change. */
    private fun Bitmap.isLike(other: Bitmap): Boolean {
        fun Bitmap.numbers() = IntArray(WIDTH * (HEIGHT - CLOCK)).also { getPixels(it, 0, WIDTH, 0, CLOCK, WIDTH, HEIGHT - CLOCK) }
        val (mine, others) = numbers() to other.numbers()
        return mine.indices.count { abs(Color.green(mine[it]) - Color.green(others[it])) > 12 } < mine.size / 200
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
            film("King Plush", "54-own-entrance")
            assertThatItIsOver()
        }
    }

    @Test
    fun aCardTurnsIntoItsHeroFirst() {
        animations(1f)
        open(slams = true) {
            film("Lord Jaraxxus", "55-hero")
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

        /** A film is over when nothing has changed for longer than it takes to load an entrance, or after a minute. */
        const val STILL_MS = 12_000L
        const val FILM_MS = 60_000L
        const val COLUMNS = 6
        const val ROWS = 4
        const val WIDTH = 300
        const val HEIGHT = 345

        /** Up to here there is the clock. */
        const val CLOCK = 20
    }
}
