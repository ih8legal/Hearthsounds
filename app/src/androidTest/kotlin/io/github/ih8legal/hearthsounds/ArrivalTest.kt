package io.github.ih8legal.hearthsounds

import android.app.UiAutomation
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Rect as PixelRect
import androidx.activity.compose.setContent
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshots.Snapshot
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performImeAction
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.unit.height
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.ui.Arrival
import io.github.ih8legal.hearthsounds.ui.FlyingCard
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Cards on their way from the library to their pages. */
@RunWith(AndroidJUnit4::class)
class ArrivalTest : ScreenTest(details = true, slams = true) {
    /**
     * Puts what is on the screen at some moments after a card was tapped next to each other.
     *
     * @param lands when it is on its page for sure, in milliseconds after the tap
     */
    private fun film(
        card: String,
        name: String,
        lands: Long = LANDS,
    ) {
        // The first time gets everything on the phone.
        openCard(card)
        shot("$name-page")
        button("Back").performClick()
        val tile = findCard(card)
        compose.waitForIdle()
        Thread.sleep(PICTURES_MS / 2)

        val phone = InstrumentationRegistry.getInstrumentation().uiAutomation
        val rows = (THERE.size + BACK.size) / COLUMNS
        val sheet = Bitmap.createBitmap(COLUMNS * WIDTH, rows * HEIGHT, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(sheet)
        var place = 0

        /** Goes on for so many milliseconds, and adds what is on the screen then. */
        fun add(passed: Long) {
            compose.mainClock.advanceTimeBy(passed)
            Thread.sleep(150) // Until that is on the screen.
            val picture = checkNotNull(phone.takeScreenshot()).copy(Bitmap.Config.ARGB_8888, false)
            val (left, top) = place % COLUMNS * WIDTH to place / COLUMNS * HEIGHT
            canvas.drawBitmap(picture, null, PixelRect(left, top, left + WIDTH, top + HEIGHT), null)
            place++
        }

        compose.mainClock.autoAdvance = false
        tile.performClick()
        for ((i, moment) in THERE.withIndex()) {
            add(moment - (THERE.getOrNull(i - 1) ?: 0L))
            if (moment == FLIES) {
                compose.onNode(hasTestTag("flying card")).assertExists()
                compose.onNodeWithTag("picture").performClick() // This must not open the full screen now.
            }
            if (moment > lands) compose.onNode(hasTestTag("flying card")).assertDoesNotExist()
        }
        // Its place in the library must not be empty any more.
        compose.onNodeWithContentDescription("Back").performClick()
        BACK.forEach(::add)
        compose.mainClock.autoAdvance = true
        Phone.save(sheet, "$name-large")
    }

    @Test
    fun anExpensiveCardLandsHard() = film("War Golem", "47-heavy-landing")

    @Test
    fun aCheapCardLandsLightly() = film("Leper Gnome", "48-light-landing")

    @Test
    fun aCardInBetweenAtNight() {
        Phone.shell("cmd uimode night yes")
        film("Chillwind Yeti", "49-medium-landing")
    }

    @Test
    fun aSpellOnlyGoesToItsPage() = film("Fireball", "50-spell", lands = GLIDED)

    @Test
    fun aCardWaitsForItsSoundButNotForLong() {
        button("change set") // Now the list is there.
        val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
        val index = runBlocking { app.repository.load().getOrThrow() }
        var arrival by mutableStateOf<Arrival?>(null)
        compose.runOnUiThread { compose.activity.setContent { arrival?.let { FlyingCard(it, index) } } }
        compose.waitForIdle()
        compose.mainClock.autoAdvance = false

        fun change(what: () -> Unit) =
            compose.runOnUiThread {
                what()
                Snapshot.sendApplyNotifications()
            }

        fun start(waits: Boolean): Arrival {
            val new = Arrival(index.cards.first { it.name == "Chillwind Yeti" }, Rect(0f, 900f, 300f, 1_320f), waits)
            new.to = Rect(200f, 100f, 800f, 940f)
            change { arrival = new }
            return new
        }

        val ready = start(waits = false)
        compose.mainClock.advanceTimeBy(LANDS)
        assertTrue(ready.hasLanded)

        // It comes down as soon as the sound is there,
        val waiting = start(waits = true)
        compose.mainClock.advanceTimeBy(LANDS)
        assertFalse(waiting.hasLanded)
        change { waiting.hasSound = true }
        compose.mainClock.advanceTimeBy(FALLS)
        assertTrue(waiting.hasLanded)

        // and also when that takes too long.
        val late = start(waits = true)
        compose.mainClock.advanceTimeBy(LANDS + 900)
        assertFalse(late.hasLanded)
        compose.mainClock.advanceTimeBy(FALLS)
        assertTrue(late.hasLanded)
        compose.mainClock.autoAdvance = true
    }

    @Test
    fun aCardThatIsHigherThanTheScreenKeepsItsSize() {
        Phone.turn(UiAutomation.ROTATION_FREEZE_90)
        button("change set") // Now the list is there.
        val search = compose.onNode(hasSetTextAction())
        search.performTextReplacement("Chillwind Yeti")
        search.performImeAction() // The keyboard leaves no room for any cards.
        val tile = button("Chillwind Yeti")
        compose.waitForIdle()
        compose.mainClock.autoAdvance = false
        tile.performClick()
        compose.mainClock.advanceTimeBy(FLIES)
        val flying = compose.onNodeWithTag("flying card").getUnclippedBoundsInRoot()
        compose.mainClock.autoAdvance = true
        button("Back")
        val landed = compose.onNode(hasContentDescription("Chillwind Yeti") and hasClickAction()).getUnclippedBoundsInRoot()
        val screen = compose.onRoot().getUnclippedBoundsInRoot()
        assertTrue("$landed on $screen", landed.height > screen.height)
        assertEquals(landed, flying)
    }

    private companion object {
        const val COLUMNS = 8
        const val WIDTH = 300
        const val HEIGHT = 667
        const val FLIES = 304L

        /** Its page has to be there before it can start, and the flight takes a bit more than half a second. */
        const val LANDS = 650L

        /** It takes less than this from above its place, and for a card that doesn't land. */
        const val FALLS = 330L
        const val GLIDED = 480L

        /** In milliseconds after the tap. */
        val THERE = listOf(32L, 112L, 208L, FLIES, 368L, 416L, 464L, 496L, 528L, 560L, 592L, 624L, 704L, 864L, 1_104L, 1_600L)

        /** The same on the way back to the library, but each after the one before. */
        val BACK = listOf(48L, 48L, 48L, 48L, 48L, 48L, 48L, 200L)
    }
}
