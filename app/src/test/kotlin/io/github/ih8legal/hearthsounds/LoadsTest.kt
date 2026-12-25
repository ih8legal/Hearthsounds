package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.data.Loads
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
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
            assertEquals(listOf(4L), gone)
            loads.get(3) { error("It should still be there") }
            loads.get(2) { error("It should still be there") }
            Unit
        }

    @Test
    fun `what nobody waits for any longer makes room too`() =
        runBlocking {
            val gone = CompletableDeferred<Int>()
            val loads = Loads<Int, Int>(scope, most = 1, onForget = { gone.complete(it) })
            loads.get(1) { 1 }
            val started = CompletableDeferred<Unit>()
            val go = CompletableDeferred<Unit>()
            val waiting =
                launch(Dispatchers.Default) {
                    loads.get(2) {
                        started.complete(Unit)
                        go.await()
                        2
                    }
                }
            started.await()
            waiting.cancelAndJoin()
            go.complete(Unit)
            assertEquals(1, withTimeout(10_000) { gone.await() })
            assertEquals(2, loads.get(2) { error("It should be there") })
        }
}
