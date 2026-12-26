package io.github.ih8legal.hearthsounds

object Moves {
    private val start = System.nanoTime()
    val lines = java.util.concurrent.CopyOnWriteArrayList<String>()
    @Volatile var frames = 0
    fun say(what: String) { lines += "${(System.nanoTime() - start) / 1_000_000} ms: $what" }
}
