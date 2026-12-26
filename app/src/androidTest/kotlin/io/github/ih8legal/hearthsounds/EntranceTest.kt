package io.github.ih8legal.hearthsounds

import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** What can be heard when a card opens. */
@RunWith(AndroidJUnit4::class)
class EntranceTest : ScreenTest(details = true, entrances = true) {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App

    @Test
    fun aCardCanBeHeardWhenItOpensUnlessThatIsOff() {
        openCard("Onyxia")
        compose.waitUntil("its entrance plays", WAIT_MS) { app.player.playback.value?.playing == true }
        val key = checkNotNull(app.player.playback.value).key
        assertTrue(key, "Entrance" in key && "Pegasus_Stinger_Deathwing" in key && "VO_EX1_562_Play_01" in key)
        text("Entrance")
        // It is only heard once, and not again after the full screen.
        compose.runOnUiThread { app.player.stop() }
        compose.onNode(hasContentDescription("Onyxia")).performClick()
        button("Close").performClick()
        button("Back")
        compose.waitForIdle()
        assertNull(app.player.playback.value)

        button("Back").performClick()
        button("Settings").performClick()
        val switch = text("Play its entrance")
        switch.assertIsOn()
        shot("46-opening-a-card")
        switch.performClick()
        switch.assertIsOff()
        button("Back").performClick()
        openCard("Onyxia")
        text("Entrance")
        Thread.sleep(2_000)
        compose.waitForIdle()
        assertNull(app.player.playback.value)
    }
}
