package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.data.Loads
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.IOException
import java.util.concurrent.atomic.AtomicInteger

class LoadsTest {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    @Test
    fun `what is asked for twice is loaded once`() =
        runBlocking {
            val loads = Loads<String, Int>(scope, most = 5)
            val times = AtomicInteger()
            val go = CompletableDeferred<Unit>()
            val asked =
                List(3) {
                    async {
                        loads.get("a") {
                            go.await()
                            times.incrementAndGet()
                        }
                    }
                }
            go.complete(Unit)
            assertEquals(listOf(1, 1, 1), asked.awaitAll())
            assertEquals(1, loads.get("a") { times.incrementAndGet() })
        }

    @Test
    fun `what failed is tried again`() =
        runBlocking {
            val loads = Loads<String, Int>(scope, most = 5)
            assertEquals("no", runCatching { loads.get("a") { throw IOException("no") } }.exceptionOrNull()?.message)
            assertEquals(7, loads.get("a") { 7 })
        }

    @Test
    fun `what wasn't used for the longest time goes first`() =
        runBlocking {
            val gone = mutableListOf<Long>()
            val loads = Loads<Long, Long>(scope, most = 10, size = { it }, onForget = { gone += it })
            for (size in listOf(3L, 4L, 2L)) loads.get(size) { size }
            loads.get(3) { error("It should still be there") }
            loads.get(5) { 5 }
            assertEquals(listOf(2L, 4L).toSet(), gone.toSet())
            loads.get(3) { error("It should still be there") }
            loads.clear()
            assertEquals(setOf(2L, 4L, 3L, 5L), gone.toSet())
        }
}
