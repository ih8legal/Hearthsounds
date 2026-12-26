package io.github.ih8legal.hearthsounds

import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.landing.Landing
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** What can be heard when a card opens. */
@RunWith(AndroidJUnit4::class)
class EntranceTest : ScreenTest(details = true, slams = true, entrances = true) {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App

    @Test
    fun aCardCanBeHeardWhenItOpensUnlessThatIsOff() {
        openCard("Loatheb")
        compose.waitUntil("its entrance plays", WAIT_MS) { app.player.playback.value?.playing == true }
        val key = checkNotNull(app.player.playback.value).key
        assertTrue(key, "Entrance" in key && "Pegasus_Stinger_Naxx_4" in key && "VO_NAX6_01_START_Play_01" in key)
        text("Entrance")
        // It is only heard once, and not again after the full screen.
        compose.runOnUiThread { app.player.stop() }
        compose.onNodeWithTag("picture").performClick()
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
        openCard("Loatheb")
        text("Entrance")
        Thread.sleep(2_000)
        compose.waitForIdle()
        assertNull(app.player.playback.value)
    }

    @Test
    fun everyLandingHasAThud() {
        chooseAllCards()
        val index = runBlocking { app.repository.load().getOrThrow() }
        for (landing in Landing.entries) {
            compose.waitUntil("$landing can be heard", WAIT_MS) { app.thuds.play(landing, index) }
        }
    }
}
