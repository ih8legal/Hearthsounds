package io.github.ih8legal.hearthsounds.audio

import android.media.AudioAttributes
import android.media.SoundPool
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound
import io.github.ih8legal.hearthsounds.landing.Landing
import kotlin.random.Random

/** Plays what the game plays when a minion lands. This can go together with anything that [SoundPlayer] plays. */
class Thuds(
    private val sounds: SoundStore,
) {
    private val pool =
        SoundPool
            .Builder()
            .setMaxStreams(2)
            .setAudioAttributes(
                AudioAttributes
                    .Builder()
                    .setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build(),
            ).build()

    /** The pool's number for each file. */
    private val numbers = HashMap<String, Int>()

    init {
        // It only says later whether it could read a file. If it couldn't, the next time may be better.
        pool.setOnLoadCompleteListener { pool, number, status ->
            if (status != 0 && numbers.values.remove(number)) pool.unload(number)
        }
    }

    /** Loads a thud, so that it can be there right in time. */
    suspend fun prepare(
        landing: Landing,
        index: CardIndex,
    ) {
        val file = file(landing, index) ?: return
        if (file in numbers) return
        val sound = sounds.load(CardSound(0, "", listOf(file)), index).getOrNull() ?: return
        if (file in numbers) return // Someone else was faster.
        val number = pool.load(sound.wav.path, 1)
        if (number != 0) numbers[file] = number
    }

    /** @return false if the thud isn't there yet. Then nothing can be heard. */
    fun play(
        landing: Landing,
        index: CardIndex,
    ): Boolean {
        val number = numbers[file(landing, index)] ?: return false
        val volume = if (landing == Landing.LIGHT) 0.75f else 1f
        return pool.play(number, volume, volume, 1, 0, LOWEST + Random.nextFloat() * (HIGHEST - LOWEST)) != 0
    }

    private fun file(
        landing: Landing,
        index: CardIndex,
    ): String? = index.landings.getOrNull(landing.ordinal)?.ifEmpty { null }

    private companion object {
        // The game changes the pitch a little each time.
        const val LOWEST = 0.9f
        const val HIGHEST = 1.1f
    }
}
