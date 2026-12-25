package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * Keeps what was loaded, and never loads the same thing twice at a time. If it gets too much, what wasn't used for the
 * longest time goes first.
 *
 * @param most how much to keep, counted with [size]
 * @param onForget gets what isn't kept any longer. Someone may still be using it.
 */
@OptIn(ExperimentalCoroutinesApi::class)
class Loads<K : Any, V : Any>(
    private val scope: CoroutineScope,
    private val most: Long,
    private val size: (V) -> Long = { 1 },
    private val onForget: (V) -> Unit = {},
) {
    private val lock = Mutex()

    /** Least recently used first. */
    private val loads = LinkedHashMap<K, Deferred<V>>(16, 0.75f, true)

    /** What [load] makes, or made before. If it failed then, it is tried again. */
    suspend fun get(
        key: K,
        load: suspend () -> V,
    ): V {
        val running =
            lock.withLock {
                loads[key]?.takeIf { !it.isCompleted || it.getCompletionExceptionOrNull() == null }
                    ?: scope.async(Dispatchers.IO) { load() }.also { loads[key] = it }
            }
        return running.await().also { lock.withLock { makeRoom() } }
    }

    /** Keeps nothing of what is loaded by now. */
    suspend fun clear() = lock.withLock { makeRoom(most = 0) }

    private fun makeRoom(most: Long = this.most) {
        var total = 0L
        for ((key, load) in loads.entries.map { it.toPair() }.asReversed()) {
            if (!load.isCompleted || load.getCompletionExceptionOrNull() != null) continue
            val loaded = load.getCompleted()
            total += size(loaded)
            if (total > most) {
                loads.remove(key)
                onForget(loaded)
            }
        }
    }
}
