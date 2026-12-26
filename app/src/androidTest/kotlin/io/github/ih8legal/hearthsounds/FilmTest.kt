package io.github.ih8legal.hearthsounds

import android.content.Context
import android.graphics.Bitmap
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import androidx.core.content.edit
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/** Scratch: a film of a landing, at its real speed. */
@RunWith(AndroidJUnit4::class)
class FilmTest : ScreenTest(details = true, slams = true) {
    init {
        InstrumentationRegistry
            .getInstrumentation()
            .targetContext
            .getSharedPreferences("library", Context.MODE_PRIVATE)
            .edit(commit = true) { putString("sort", "MANA_DOWN") }
    }

    private val isCard =
        SemanticsMatcher("is a card") {
            it.config.getOrNull(SemanticsProperties.Role) == Role.Button &&
                it.config.getOrNull(SemanticsProperties.ContentDescription) != null &&
                it.layoutInfo.isPlaced && it.boundsInRoot.height > 300
        }

    @Test
    fun film() {
        val phone = InstrumentationRegistry.getInstrumentation().uiAutomation
        val folder = File(InstrumentationRegistry.getInstrumentation().targetContext.externalCacheDir, "film")
        folder.deleteRecursively()
        folder.mkdirs()
        button("change set")
        compose.waitUntil(WAIT_MS) { compose.onAllNodes(isCard).fetchSemanticsNodes().size > 3 }
        // Once without filming, so that everything is on the phone.
        shot("60-before")
        for (i in listOf(3, 0)) {
            compose.onAllNodes(isCard)[i].performClick()
            button("Back")
            shot("61-page-$i")
            button("Back").performClick()
            button("change set")
        }
        compose.waitForIdle()
        Thread.sleep(3_000)
        var frame = 0

        fun take(frames: Int) =
            repeat(frames) {
                compose.mainClock.advanceTimeByFrame()
                Thread.sleep(110)
                val picture = checkNotNull(phone.takeScreenshot()).copy(Bitmap.Config.ARGB_8888, false)
                val small = Bitmap.createScaledBitmap(picture, 540, 1200, true)
                File(folder, "%03d.jpg".format(frame++)).outputStream().use { small.compress(Bitmap.CompressFormat.JPEG, 90, it) }
            }
        compose.mainClock.autoAdvance = false
        take(24)
        compose.onAllNodes(isCard)[3].performClick()
        take(140)
        compose.onNodeWithContentDescription("Back").performClick()
        take(40)
        compose.onAllNodes(isCard)[0].performClick()
        take(200)
        compose.mainClock.autoAdvance = true
        Phone.shell("mkdir -p /sdcard/Download/shots")
        Phone.shell("cp -r ${folder.path} /sdcard/Download/shots/")
    }
}
