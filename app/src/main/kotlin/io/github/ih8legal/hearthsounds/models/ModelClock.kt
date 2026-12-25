package io.github.ih8legal.hearthsounds.models

import kotlin.random.Random

/**
 * Says what moment of a scene it is. The part where not much happens usually comes again before the rest does, like in
 * the game. Only the first time it goes right through, so that nobody has to wait for the best part.
 */
class ModelClock(
    private val length: Float,
    private val idle: List<Float>?,
    private val random: Random = Random,
) {
    private var shownAt = 0L
    private var last = 0L
    private var isFirst = true

    /** The moment in the scene. */
    var moment = 0.0
        private set

    /** How long it has been shown. Some things don't care about what happens in the scene. */
    var seconds = 0.0
        private set

    /** @param now in nanoseconds */
    fun goTo(now: Long) {
        if (shownAt == 0L) {
            shownAt = now
            last = now
        }
        // After a pause it goes on where it was.
        val passed = ((now - last) / 1e9).coerceIn(0.0, LONGEST_STEP)
        last = now
        seconds += passed
        val before = moment
        moment += passed
        if (idle != null) {
            val (from, to) = idle
            if (before < to && moment >= to && !isFirst && random.nextFloat() < CHANCE) moment -= to - from
        }
        if (moment >= length) {
            moment = (moment - length).coerceIn(0.0, LONGEST_STEP)
            isFirst = false
        }
    }

    private companion object {
        /** How often the idle part comes again. That's the number in the game's files. */
        const val CHANCE = 0.65f
        const val LONGEST_STEP = 0.1
    }
}
