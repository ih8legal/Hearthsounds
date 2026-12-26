package io.github.ih8legal.hearthsounds

import android.os.SystemClock

/** Scratch: notes for the tests. */
object Moves {
    val lines = java.util.Collections.synchronizedList(mutableListOf<String>())
    private val start = SystemClock.uptimeMillis()

    fun say(what: String) {
        lines += "${SystemClock.uptimeMillis() - start} $what"
    }
}
