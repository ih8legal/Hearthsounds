package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Picture
import android.os.Build
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.SdkSuppress
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.art.ArtList
import io.github.ih8legal.hearthsounds.art.ArtStore
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.art.LoadedLook
import io.github.ih8legal.hearthsounds.art.LookPainter
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.GameServers
import io.github.ih8legal.hearthsounds.data.PartStore
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.security.MessageDigest
import java.util.Collections
import java.util.zip.GZIPOutputStream
import kotlin.math.abs
import kotlin.math.roundToInt
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Gets real golden and signature art out of the game's files on Blizzard's servers, and draws it. */
@RunWith(AndroidJUnit4::class)
@SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
class GameArtTest {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val folders = mutableListOf<File>()

    /** The addresses that were asked, in order. */
    private val asked = Collections.synchronizedList(mutableListOf<String>())

    private val json = Json { ignoreUnknownKeys = true }

    private fun bundled(name: String): String = app.assets.open(name).use { it.readBytes().decodeToString() }

    /** The card list in the app. The app itself could have a newer one by now, which may not fit the art in it. */
    private fun index(): CardIndex = json.decodeFromString(bundled("index.json"))

    private fun CardIndex.find(id: String): Card = checkNotNull(card(id)) { "$id isn't in the list" }

    private fun newFolder() = File(app.cacheDir, "test-${System.nanoTime()}").also { folders += it }

    /** A store with nothing in it yet. [answer] can stand in for a server, or fail like one. */
    private fun store(
        folder: File = newFolder(),
        answer: (Interceptor.Chain) -> Response = { it.proceed(it.request()) },
    ): ArtStore {
        val client =
            OkHttpClient
                .Builder()
                .addInterceptor { chain ->
                    asked += chain.request().url.toString()
                    answer(chain)
                }.build()
        return ArtStore(
            DrawingLists(app.assets::open, File(folder, "art"), client) { json.decodeFromString<ArtList>(it) },
            PartStore(File(folder, "textures"), GameServers(client)),
            scope,
        )
    }

    @After
    fun tidy() {
        scope.cancel()
        folders.forEach { it.deleteRecursively() }
    }

    /** Draws the whole picture, with what is around it. */
    private fun draw(
        art: LoadedLook,
        seconds: Double,
    ): Bitmap {
        val painter = LookPainter(art, withBars = true)
        painter.seconds = seconds
        val picture = Picture()
        val canvas = Canvas(picture.beginRecording(SIDE, SIDE))
        CanvasDrawScope().draw(Density(1f), LayoutDirection.Ltr, canvas, Size(SIDE.toFloat(), SIDE.toFloat())) {
            with(painter) { draw(size) }
        }
        picture.endRecording()
        return Bitmap.createBitmap(picture, SIDE, SIDE, Bitmap.Config.ARGB_8888)
    }

    /** How bright each of 8 by 8 squares is, from 0 to z. Red counts the most, so mixed up colors show too. */
    private fun squares(picture: Bitmap): String {
        val square = SIDE / 8
        val pixels = IntArray(SIDE * SIDE)
        picture.getPixels(pixels, 0, SIDE, 0, 0, SIDE, SIDE)
        val sums = DoubleArray(64)
        for ((i, pixel) in pixels.withIndex()) {
            val light = 0.5 * Color.red(pixel) + 0.3 * Color.green(pixel) + 0.2 * Color.blue(pixel)
            sums[i / SIDE / square * 8 + i % SIDE / square] += light / 255 / (square * square)
        }
        return sums.joinToString("") { (it * 35).roundToInt().toString(36) }
    }

    private fun fits(
        found: String,
        known: String,
    ) = found.length == known.length && found.indices.all { abs(found[it].digitToInt(36) - known[it].digitToInt(36)) <= 1 }

    @Test
    fun everyWayOfDrawingLooksRight() =
        runBlocking {
            val index = index()
            val store = store()
            val all = Bitmap.createBitmap(2 * SIDE, KNOWN.size * SIDE, Bitmap.Config.ARGB_8888)
            val problems =
                KNOWN.withIndex().flatMap { (row, known) ->
                    val art = store.load(index.find(known.card), ArtVersion.valueOf(known.version), index).getOrThrow()
                    listOf(1.0 to known.atOne, 7.3 to known.atSeven).withIndex().mapNotNull { (column, case) ->
                        val (seconds, squares) = case
                        val picture = draw(art, seconds)
                        android.graphics.Canvas(all).drawBitmap(picture, column * SIDE.toFloat(), row * SIDE.toFloat(), null)
                        val found = squares(picture)
                        if (fits(found, squares)) null else "${known.card} after $seconds s:\n$found instead of\n$squares"
                    }
                }
            Phone.save(all, "35-moving-art")
            assertEquals(emptyList<String>(), problems)
        }

    @Test
    fun theListsKnowEveryVersionOfEveryCard() {
        val index = index()
        for ((set, cards) in index.cards.filter { it.versions.isNotEmpty() }.groupBy { it.set }) {
            val text = bundled("art/$set.json")
            assertEquals(mark(text), index.set(set)?.art)
            val list = json.decodeFromString<ArtList>(text)
            for (card in cards) {
                for (version in card.versions) {
                    val look = checkNotNull(list.look(card.id, version)) { "${card.id} $version" }
                    look.textures.forEach(list::texture)
                }
            }
        }
        val versions = index.cards.flatMap { it.versions }.groupingBy { it }.eachCount()
        assertTrue(versions.toString(), versions.getValue("golden") > 6_000 && versions.getValue("signature") > 400)
        assertEquals(setOf("golden", "signature"), versions.keys)
    }

    @Test
    fun artFromAllOverTheListCanBeDrawn() =
        runBlocking {
            val index = index()
            val store = store()
            val all = index.cards.flatMap { card -> ArtVersion.of(card).drop(1).map { card to it } }
            val some = all.indices.step(all.size / 40).map(all::get)
            val start = System.nanoTime()
            val results = some.map { (card, version) -> async { "${card.id} $version" to store.load(card, version, index) } }.awaitAll()
            Phone.report("${some.size} moving pictures in ${(System.nanoTime() - start) / 1_000_000} ms")
            assertEquals(emptyList<String>(), results.filter { it.second.isFailure }.map { "${it.first}: ${it.second}" })
            for ((name, art) in results) {
                val picture = squares(draw(art.getOrThrow(), 1.0))
                assertTrue("$name is empty: $picture", picture.toSet().size > 4)
            }
        }

    @Test
    fun whatWasLoadedOnceStaysOnThePhone() =
        runBlocking {
            val index = index()
            val folder = newFolder()
            val card = index.find("BE_012")
            store(folder).load(card, ArtVersion.GOLDEN, index).getOrThrow()
            assertTrue(asked.isNotEmpty())
            asked.clear()
            store(folder).load(card, ArtVersion.GOLDEN, index).getOrThrow()
            assertEquals(emptyList<String>(), asked)

            // One that can't be read is downloaded again.
            val kept = checkNotNull(File(folder, "textures").listFiles()).first()
            kept.writeText("Something else")
            store(folder).load(card, ArtVersion.GOLDEN, index).getOrThrow()
            assertEquals(1, asked.size)
        }

    @Test
    fun artThatCouldntLoadCanBeTriedAgain() =
        runBlocking {
            val index = index()
            val card = index.find("BE_012")
            var online = false
            val store = store { if (online) it.proceed(it.request()) else throw IOException("No connection") }
            assertTrue(store.load(card, ArtVersion.SIGNATURE, index).isFailure)
            online = true
            store.load(card, ArtVersion.SIGNATURE, index).getOrThrow()
            Unit
        }

    private fun mark(text: String): String =
        MessageDigest.getInstance("SHA-1").digest(text.toByteArray()).joinToString("") { "%02x".format(it) }.take(12)

    /** The card list after a change of how the cards of a set are drawn. */
    private fun changed(
        index: CardIndex,
        set: String,
        mark: String,
    ): CardIndex = index.copy(sets = index.sets.map { if (it.id == set) it.copy(art = mark) else it })

    @Test
    fun aChangedListIsDownloadedOnce() =
        runBlocking {
            val index = index()
            val list = bundled("art/CORE.json") + " "
            val new = changed(index, "CORE", mark(list))
            val (first, second) = new.cards.filter { it.set == "CORE" && "golden" in it.versions }
            val zipped = ByteArrayOutputStream()
            GZIPOutputStream(zipped).use { it.write(list.toByteArray()) }
            val answer = { chain: Interceptor.Chain ->
                val request = chain.request()
                if (request.url.host != LISTS) {
                    chain.proceed(request)
                } else {
                    Response
                        .Builder()
                        .request(request)
                        .protocol(Protocol.HTTP_1_1)
                        .code(200)
                        .message("OK")
                        .body(zipped.toByteArray().toResponseBody())
                        .build()
                }
            }
            val folder = newFolder()
            val store = store(folder, answer)
            store.load(first, ArtVersion.GOLDEN, new).getOrThrow()
            store.load(second, ArtVersion.GOLDEN, new).getOrThrow()
            store(folder, answer).load(first, ArtVersion.GOLDEN, new).getOrThrow()
            val lists = asked.filter { LISTS in it }
            assertEquals(1, lists.size)
            assertTrue(lists.single(), lists.single().endsWith("/card-list/art-${index.schema}/CORE.json.gz"))
        }

    @Test
    fun withoutTheNewListTheOneInTheAppIsUsedForNow() =
        runBlocking {
            val index = index()
            val card = index.find("BE_012")
            val new = changed(index, card.set, "something new")
            val store = store { if (it.request().url.host == LISTS) throw IOException("No connection") else it.proceed(it.request()) }
            store.load(card, ArtVersion.GOLDEN, new).getOrThrow()
            assertEquals(1, asked.count { LISTS in it })
            // The next one asks again, because there could be a connection by now.
            store.load(card, ArtVersion.SIGNATURE, new).getOrThrow()
            assertEquals(2, asked.count { LISTS in it })
        }

    /** What a version of a card's art looks like after one second and after 7.3. */
    private class Known(
        val card: String,
        val version: String,
        val atOne: String,
        val atSeven: String,
    )

    private companion object {
        const val SIDE = 256
        const val LISTS = "raw.githubusercontent.com"

        /**
         * Together, these use everything that the app can draw: layers that flow, follow each other, bend the picture and
         * wander, and effects that scroll, turn, swing, pulse, cover and add light. When this was written down, another
         * program had drawn them from the game's files, and someone had looked at the pictures.
         */
        val KNOWN =
            listOf(
                Known(
                    "EX1_298",
                    "GOLDEN",
                    "69behie49cfjnkf4cgegomf3dhieedf39kpmfke59mmjjif4crolgc958lljbb97",
                    "79behhd39bfjnkg5cfegomf4gihfeed38jolfje5blmljig4brolfc956mlidc98",
                ),
                Known(
                    "BE_012",
                    "GOLDEN",
                    "yeihihgzyffdghgyyhbcedhyyb9ccdgyyefeahfyycea7chyy7566dgxwcaeeeiy",
                    "yeighffzyffdggizyhbcfdiyyb9ccdhyydffahgyybea7dfyy7557dhywaa9ejiy",
                ),
                Known(
                    "BE_012",
                    "SIGNATURE",
                    "zwrvuswzzpghgeszzqgggdrzzqeadeqzzqcbdgrzzp76dgqzzp886apzztiiiitz",
                    "zwruuswzzpiigerzzqghhdrzzqfadeqzzqebdgrzzp76eiqzzp886bpzztiihiuz",
                ),
                Known(
                    "UNG_108",
                    "GOLDEN",
                    "tvtutpll8daaad869b89ccc6b98dahd5caadbfdafdd9dcdd7afbehgeiinoqqqq",
                    "uwtutpkm9dbaad86ab79ccc6b98cahd5caadbfd9fcdadcfe8aecfgffiimoqqpp",
                ),
                Known(
                    "BOT_283",
                    "GOLDEN",
                    "zbcec8izzdfhgelzzfdeiglzzgiegimzzjmddinzzjmefgozzhijhemzzfhhdaiz",
                    "ybcec9gxyfehfekwzgdfjgkzzghdhinzyjkedhozzilddjozzgjolgnzzdhhfajz",
                ),
                Known(
                    "KAR_037",
                    "GOLDEN",
                    "kchhgdgzjhnmhejzhedcbemzh8998hlzhckgbdmzjclgdfgzkcefhgkzkggghijz",
                    "jaehggizkgmmifizheddccizh8a99gkzhclfdelzialfdcgzlfggdknzmdcgemlz",
                ),
                Known(
                    "BOT_422",
                    "GOLDEN",
                    "zfjkigczzdfbddfzz9acd9czz8dadnfyz5bonprxz86dhmppz8868beqz56546ay",
                    "zejkigczzefbdefzz9acd9bzz8dbdmfyz5bnqoqwz86cglnqz8867binz56547ay",
                ),
                Known(
                    "TOY_524",
                    "SIGNATURE",
                    "zupqqqvzzn7ac7myzqeffdqzzpifhguzzreefdszzqflneszzqhlkdrzzxurtuyz",
                    "ztnqqpvzzl5ab7ozzpdffdozzrjfhgtzzpefgetzzqglmeszzqgkjdrzzxurtuyz",
                ),
                Known(
                    "RLK_029",
                    "SIGNATURE",
                    "zvmqrqvzzue9fmuzzwi9eovzzvhbdivzzuabbivzzvceacvzzuikikwzzxtstuyz",
                    "zvmqrqvzzue9fmuzzwi9eovzzvhbdivzzuabbivzzvceacvzzuikikwzzxtstuyz",
                ),
                Known(
                    "HERO_02ba",
                    "GOLDEN",
                    "kjkg8bkfjlpe8fbhnhkdcdbca7cechd88e5fhijed7c8blhbccbca9dbcada76c7",
                    "mkme8cihfigc9fhkmgkdcdbdb6beche87e5ghikfe6d9clhbbcada9dbcaca65c6",
                ),
                Known(
                    "CS2_023",
                    "GOLDEN",
                    "pqtvvsoqdpxuuwofhsytuupaciuwxppe9hqnmlh7bklccmh56fceada937fgbjjj",
                    "pruvvtoqcnxuuxnfgrytuutccjvwxoof9jqmmmi7blldcmh56fbeada937fgbjjj",
                ),
            )
    }
}
