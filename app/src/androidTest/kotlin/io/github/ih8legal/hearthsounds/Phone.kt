package io.github.ih8legal.hearthsounds

import android.os.ParcelFileDescriptor
import androidx.test.platform.app.InstrumentationRegistry

/** Things a test does to the phone itself. */
object Phone {
    /** CI collects this folder and prints the pictures into its log. */
    private const val SHOTS = "/sdcard/Download/shots"

    fun shell(command: String) {
        val output = InstrumentationRegistry.getInstrumentation().uiAutomation.executeShellCommand(command)
        ParcelFileDescriptor.AutoCloseInputStream(output).use { it.readBytes() }
    }

    fun screenshot(name: String) {
        shell("mkdir -p $SHOTS")
        shell("screencap -p $SHOTS/$name.png")
    }
}
