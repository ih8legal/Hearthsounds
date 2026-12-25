package io.github.ih8legal.hearthsounds

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.data.CardRepository
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.zip.GZIPOutputStream

/** How the app gets a newer card list without an update of the app itself. */
@RunWith(AndroidJUnit4::class)
class CardRepositoryTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val folder = File(context.cacheDir, "test-cards-${System.nanoTime()}")

    /** What the app asked for, and what the server has. */
    private val asked = mutableListOf<Request>()
    private var published: ByteArray? = null
    private var mark = "\"1\""

    private fun list(
        built: String,
        schema: Int = 2,
        cards: String = """{"id":"A","name":"Made $built","set":"BE","classes":["MAGE"],"type":"MINION","rarity":"RARE"}""",
        game: String = """{"version":"37","servers":[],"files":[],"headers":{},"sounds":""}""",
    ) = """{"schema":$schema,"built":"$built","art":"a","groups":[],"sets":[],"cards":[$cards],"game":$game}"""

    private fun zipped(text: String) = ByteArrayOutputStream().also { out -> GZIPOutputStream(out).use { it.write(text.toByteArray()) } }.toByteArray()

    private fun repository(bundled: String) =
        CardRepository(
            { bundled.byteInputStream() },
            folder,
            OkHttpClient
                .Builder()
                .addInterceptor { chain ->
                    asked += chain.request()
                    val body = published ?: throw IOException("No connection")
                    val same = chain.request().header("If-None-Match") == mark
                    Response
                        .Builder()
                        .request(chain.request())
                        .protocol(Protocol.HTTP_1_1)
                        .code(if (same) 304 else 200)
                        .message("")
                        .header("ETag", mark)
                        .body((if (same) ByteArray(0) else body).toResponseBody())
                        .build()
                }.build(),
        )

    private fun CardRepository.built() = runBlocking { load().getOrThrow().built }

    private fun CardRepository.refresh() = runBlocking { refresh(load().getOrThrow())?.built }

    @After
    fun tidy() {
        folder.deleteRecursively()
    }

    @Test
    fun aNewerListIsUsedAtOnceAndNextTime() {
        val app = repository(list("2026-12-24T12:00:00Z"))
        published = zipped(list("2026-12-25T12:00:00Z"))
        assertEquals("2026-12-25T12:00:00Z", app.refresh())
        assertEquals("2026-12-25T12:00:00Z", app.built())
        assertEquals("2026-12-25T12:00:00Z", repository(list("2026-12-24T12:00:00Z")).built())
    }

    @Test
    fun theSameListIsNotDownloadedTwice() {
        val app = repository(list("2026-12-24T12:00:00Z"))
        published = zipped(list("2026-12-23T12:00:00Z"))
        assertNull(app.refresh()) // older than the one in the app
        assertEquals("2026-12-24T12:00:00Z", app.built())
        assertNull(app.refresh())
        assertEquals(listOf(null, mark), asked.map { it.header("If-None-Match") })

        mark = "\"2\""
        published = zipped(list("2026-12-26T12:00:00Z"))
        assertEquals("2026-12-26T12:00:00Z", app.refresh())
    }

    @Test
    fun anUpdateOfTheAppCanBringANewerListThanTheSavedOne() {
        published = zipped(list("2026-12-25T12:00:00Z"))
        repository(list("2026-12-24T12:00:00Z")).refresh()
        assertEquals("2027-01-01T12:00:00Z", repository(list("2027-01-01T12:00:00Z")).built())
    }

    @Test
    fun anUpdateOfTheAppCanNeedAnotherLayoutThanTheSavedListHas() {
        published = zipped(list("2026-12-25T12:00:00Z"))
        repository(list("2026-12-24T12:00:00Z")).refresh()
        val updated = repository(list("2026-12-23T12:00:00Z", schema = 3))
        assertEquals("2026-12-23T12:00:00Z", updated.built())

        mark = "\"3\""
        published = zipped(list("2026-12-26T12:00:00Z", schema = 3))
        assertEquals("2026-12-26T12:00:00Z", updated.refresh())
        assertEquals("2026-12-26T12:00:00Z", updated.built())
        assertEquals(listOf("index-2.json.gz", "index-3.json.gz"), asked.map { it.url.pathSegments.last() })
    }

    @Test
    fun problemsLeaveTheOldListInPlace() {
        val app = repository(list("2026-12-24T12:00:00Z"))
        val later = "2026-12-30T12:00:00Z"
        val bad =
            listOf(
                null,
                "404: Not Found".toByteArray(),
                zipped(list(later)).copyOf(100),
                zipped(list(later).dropLast(5)),
                zipped(list(later, schema = 1)),
                zipped(list(later, cards = "")),
                zipped(list(later, game = "null")),
            )
        for (body in bad) {
            published = body
            mark = "\"${body?.size}\""
            assertNull(app.refresh())
            assertEquals("2026-12-24T12:00:00Z", app.built())
        }
    }

    @Test
    fun aDamagedSavedListIsDroppedAndDownloadedAgain() {
        val app = repository(list("2026-12-24T12:00:00Z"))
        published = zipped(list("2026-12-25T12:00:00Z"))
        app.refresh()
        val saved = checkNotNull(folder.listFiles()).single { it.name == "index.json" }
        saved.writeText(saved.readText().dropLast(9))
        assertEquals("2026-12-24T12:00:00Z", app.built())
        assertEquals("2026-12-25T12:00:00Z", app.refresh())
        assertEquals("2026-12-25T12:00:00Z", app.built())
    }

    @Test
    fun theListInsideTheAppIsRecognizedByItsStart() =
        runBlocking {
            val app = CardRepository({ context.assets.open("index.json") }, folder, OkHttpClient())
            val start = System.nanoTime()
            val index = app.load().getOrThrow()
            Phone.report("The whole card list loads in ${(System.nanoTime() - start) / 1_000_000} ms")
            assertTrue(index.built, Regex("\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\dZ").matches(index.built))
            val head = context.assets.open("index.json").use { it.buffered().iterator().asSequence().take(100).toList() }
            val about = "{\"schema\":${index.schema},\"built\":\"${index.built}\""
            assertTrue(head.toByteArray().decodeToString().startsWith(about))
        }
}
