package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.async
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * Keeps what was loaded, and never loads the same thing twice at a time. If it gets too much, what wasn't used for the
 * longest time goes first.
 *
 * @param scope where the loads run. They are finished even if nobody waits for them any longer.
 * @param most how much to keep, counted with [size]
 * @param onForget gets what isn't kept any longer. Someone may still be using it.
 */
class Loads<K : Any, V : Any>(
    private val scope: CoroutineScope,
    private val most: Long,
    private val size: (V) -> Long = { 1 },
    private val onForget: (V) -> Unit = {},
) {
    private val lock = Mutex()
    private val running = HashMap<K, Deferred<V>>()

    /** Least recently used first. */
    private val kept = LinkedHashMap<K, V>()

    /** What [load] makes, or made before. If it failed then, it is tried again. */
    suspend fun get(
        key: K,
        load: suspend () -> V,
    ): V {
        val loading =
            lock.withLock {
                kept.remove(key)?.let {
                    kept[key] = it
                    return it
                }
                running.getOrPut(key) { scope.async(ioDispatcher) { keep(key, runCatching { load() }) } }
            }
        return loading.await()
    }

    private suspend fun keep(
        key: K,
        loaded: Result<V>,
    ): V {
        lock.withLock {
            running.remove(key)
            loaded.onSuccess {
                kept[key] = it
                makeRoom()
            }
        }
        return loaded.getOrThrow()
    }

    private fun makeRoom() {
        var total = 0L
        for ((key, one) in kept.entries.map { it.toPair() }.asReversed()) {
            total += size(one)
            if (total > most) {
                kept.remove(key)
                onForget(one)
            }
        }
    }
}
