package io.github.ih8legal.hearthsounds

import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.audio.Playback
import io.github.ih8legal.hearthsounds.landing.Landing
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CopyOnWriteArrayList

/** What can be heard when a card opens. */
@RunWith(AndroidJUnit4::class)
class EntranceTest : ScreenTest(details = true, slams = true, entrances = true) {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
    private val scope = CoroutineScope(Dispatchers.Default)

    /** Each time that something started to play. Compose's tests wait until the screen stops changing, and then it is over. */
    private val heard = CopyOnWriteArrayList<String>()

    @Before
    fun listen() {
        scope.launch {
            var before: Playback? = null
            app.player.playback.collect { now ->
                if (now?.playing == true && before?.playing != true) heard += now.key
                before = now
            }
        }
    }

    @After
    fun stopListening() = scope.cancel()

    @Test
    fun aCardCanBeHeardWhenItOpensUnlessThatIsOff() {
        // The first time it can take too long to get it.
        openCard("Loatheb")
        shot("52-entrance")
        button("Back").performClick()
        heard.clear()
        openCard("Loatheb")
        compose.waitUntil("its entrance plays", WAIT_MS) { heard.isNotEmpty() }
        val key = heard.single()
        assertTrue(key, "Entrance" in key && "Pegasus_Stinger_Naxx_4" in key && "VO_NAX6_01_START_Play_01" in key)
        text("Entrance")
        // It is only heard once, and not again after the full screen.
        heard.clear()
        compose.onNodeWithTag("picture").performClick()
        button("Close").performClick()
        button("Back")
        Thread.sleep(QUIET_MS)
        compose.waitForIdle()
        assertEquals(emptyList<String>(), heard)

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
        Thread.sleep(QUIET_MS)
        compose.waitForIdle()
        assertEquals(emptyList<String>(), heard)
    }

    @Test
    fun aSpellSoundsLikeItIsCast() {
        openCard("Fireball")
        compose.waitUntil("it is cast", WAIT_MS) { heard.isNotEmpty() }
        assertTrue(heard.first(), "Cast" in heard.first() && "Shared_Fire_Impact" in heard.first())
        text("Cast")
        shot("53-cast")
    }

    @Test
    fun everyLandingHasAThud() {
        button("change set") // Now the sounds are being loaded.
        val index = runBlocking { app.repository.load().getOrThrow() }
        for (landing in Landing.entries) {
            compose.waitUntil("$landing can be heard", WAIT_MS) { app.thuds.play(landing, index) }
        }
    }

    private companion object {
        /** Long enough to be sure that nothing starts. */
        const val QUIET_MS = 2_000L
    }
}
