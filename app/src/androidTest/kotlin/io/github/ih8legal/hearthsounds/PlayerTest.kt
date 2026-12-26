package io.github.ih8legal.hearthsounds

import androidx.lifecycle.SavedStateHandle
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.audio.LoadedSound
import io.github.ih8legal.hearthsounds.audio.Pcm
import io.github.ih8legal.hearthsounds.audio.WavWriter
import io.github.ih8legal.hearthsounds.audio.write
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.ui.LibraryViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeout
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import kotlin.math.PI
import kotlin.math.sin

/** What happens to a sound that was asked for while it was still loading, and what comes back after a restart. */
@RunWith(AndroidJUnit4::class)
class PlayerTest {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
    private val player = app.player
    private val beep = beep(ms = 600)

    private fun beep(ms: Int): LoadedSound {
        val rate = 44_100
        val samples = ShortArray(rate * ms / 1000) { (sin(2 * PI * 440 * it / rate) * 8_000).toInt().toShort() }
        val wav = File.createTempFile("beep", ".wav", app.cacheDir)
        WavWriter.write(Pcm(samples, 1, rate), wav)
        return LoadedSound(wav, FloatArray(4) { 1f }, ms.toLong())
    }

    private fun onMain(test: suspend () -> Unit) = runBlocking { withContext(Dispatchers.Main) { withTimeout(10_000) { test() } } }

    @After
    fun tidy() {
        onMain { player.stop() }
        beep.wav.delete()
    }

    @Test
    fun pickingAnotherSoundDropsTheOneStillLoading() =
        onMain {
            player.want("loading")
            assertTrue(player.toggle("ready", beep))
            assertNull(player.waiting.value)
            assertEquals("ready", player.playback.value?.key)
        }

    @Test
    fun leavingTheAppDropsTheOneStillLoading() =
        onMain {
            player.want("loading")
            player.stop()
            assertNull(player.waiting.value)
        }

    @Test
    fun aSoundEndingByItselfKeepsTheNextOneWaiting() =
        onMain {
            player.toggle("first", beep)
            player.want("next")
            player.playback.first { it == null }
            assertEquals("next", player.waiting.value)
        }

    @Test
    fun onlyTheWaitingSoundCanWithdrawItself() =
        onMain {
            player.want("mine")
            player.forget("another")
            assertEquals("mine", player.waiting.value)
            player.forget("mine")
            assertNull(player.waiting.value)
        }

    @Test
    fun aSoundThatCantBePlayedIsReportedAndNothingElseHappens() =
        onMain {
            val noise = File.createTempFile("noise", ".wav", app.cacheDir)
            noise.writeText("This is not a sound.")
            for (file in listOf(noise, File(app.cacheDir, "missing.wav"))) {
                assertFalse(player.toggle("broken", LoadedSound(file, FloatArray(4), 1)))
                assertNull(player.playback.value)
            }
            noise.delete()
            assertTrue(player.toggle("ready", beep))
        }

    @Test
    fun theSearchAndItsResultsComeBackTogether() =
        onMain {
            val saved = SavedStateHandle()
            val before = LibraryViewModel(app, saved)
            before.choice.filterNotNull().first()
            val filters = Filters(types = setOf("MINION"), costs = setOf(7))
            before.search("giant")
            before.filter(filters)
            before.choosePage("MAGE")

            val after = LibraryViewModel(app, saved)
            val choice = after.choice.filterNotNull().first()
            assertEquals("giant", choice.query)
            assertEquals(filters, choice.filters)
            assertEquals("MAGE", after.page.value)
            assertEquals(choice, after.results.filterNotNull().first().choice)
        }

    @Test
    fun filtersThatAnOlderVersionSavedStillWork() =
        onMain {
            val saved = SavedStateHandle(mapOf("filters" to """{"classes":["MAGE"],"costs":[7]}"""))
            val choice = LibraryViewModel(app, saved).choice.filterNotNull().first()
            assertEquals(Filters(costs = setOf(7)), choice.filters)
        }
}
