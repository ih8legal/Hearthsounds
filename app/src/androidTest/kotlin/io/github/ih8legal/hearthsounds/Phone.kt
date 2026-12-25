package io.github.ih8legal.hearthsounds

import android.os.ParcelFileDescriptor
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File

/** Things a test does to the phone itself. */
object Phone {
    /** CI collects this folder and prints the pictures into its log. */
    private const val SHOTS = "/sdcard/Download/shots"

    fun shell(command: String) {
        val output = InstrumentationRegistry.getInstrumentation().uiAutomation.executeShellCommand(command)
        ParcelFileDescriptor.AutoCloseInputStream(output).use { it.readBytes() }
    }

    /** Adds a line to a report that CI prints into its log too. */
    fun report(line: String) {
        val file = File(InstrumentationRegistry.getInstrumentation().targetContext.externalCacheDir, "report.txt")
        file.appendText(line + "\n")
        shell("mkdir -p $SHOTS")
        shell("cp ${file.path} $SHOTS/report.txt")
    }

    fun turn(rotation: Int) {
        InstrumentationRegistry.getInstrumentation().uiAutomation.setRotation(rotation)
    }

    fun screenshot(name: String) {
        shell("mkdir -p $SHOTS")
        shell("screencap -p $SHOTS/$name.png")
    }
}
