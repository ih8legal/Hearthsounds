package io.github.ih8legal.hearthsounds

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.data.CardIndex
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.decodeFromStream
import org.junit.Test
import org.junit.runner.RunWith

@OptIn(ExperimentalSerializationApi::class)
@RunWith(AndroidJUnit4::class)
class LoadTimeTest {
    @Test
    fun times() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val json = Json { ignoreUnknownKeys = true }
        val s = CardIndex.serializer()
        fun text() = context.assets.open("index.json").use { it.reader().readText() }
        val cards = text().substringBeforeLast(",\"game\":{") + "}"
        val bytes = cards.toByteArray()
        val ways =
            listOf<Pair<String, () -> Any>>(
                "all, stream" to { context.assets.open("index.json").use { json.decodeFromStream(s, it) } },
                "all, text" to { json.decodeFromString(s, text()) },
                "cards, stream" to { bytes.inputStream().use { json.decodeFromStream(s, it) } },
                "cards, text" to { json.decodeFromString(s, bytes.inputStream().reader().readText()) },
                "only reading" to { text() },
            )
        for (round in 1..7) {
            val times = ways.map { (name, way) -> val t = System.nanoTime(); way(); "$name ${(System.nanoTime() - t) / 1_000_000}" }
            Phone.report("round $round: " + times.joinToString("; "))
        }
    }
}
