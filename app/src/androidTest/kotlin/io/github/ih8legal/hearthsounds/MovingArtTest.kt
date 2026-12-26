package io.github.ih8legal.hearthsounds

import android.os.Build
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.SdkSuppress
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Cards that move all the time. */
@RunWith(AndroidJUnit4::class)
class MovingArtTest : OutsideTest() {
    private fun open(
        card: String,
        view: String,
        look: () -> Unit,
    ) = open(slams = false) {
        search(card)
        tap(card)
        choose(view)
        Thread.sleep(PICTURES_MS)
        look()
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
        const val PICTURES_MS = 6_000L
    }
}
