package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Picture
import android.os.Build
import androidx.annotation.RequiresApi
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.SdkSuppress
import androidx.test.platform.app.InstrumentationRegistry
import coil3.ImageLoader
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import coil3.request.ErrorResult
import coil3.request.ImageRequest
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.art.LookPainter
import io.github.ih8legal.hearthsounds.art.loadArt
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.cards.CardLook
import io.github.ih8legal.hearthsounds.cards.CardPictures
import io.github.ih8legal.hearthsounds.cards.FrameList
import io.github.ih8legal.hearthsounds.cards.GoldenCardPainter
import io.github.ih8legal.hearthsounds.cards.WholeCard
import io.github.ih8legal.hearthsounds.cards.WholeCardFetcher
import io.github.ih8legal.hearthsounds.cards.face
import io.github.ih8legal.hearthsounds.cards.hasGoldenFrame
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.GameServers
import io.github.ih8legal.hearthsounds.data.PartStore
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
import okhttp3.Response
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.io.IOException
import java.util.Collections

/** Draws whole cards with what is in the game's files on Blizzard's servers. */
@RunWith(AndroidJUnit4::class)
class WholeCardTest {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val folders = mutableListOf<File>()

    /** The addresses that were asked, in order. */
    private val asked = Collections.synchronizedList(mutableListOf<String>())

    private val json = Json { ignoreUnknownKeys = true }

    private fun bundled(name: String): String = app.assets.open(name).use { it.readBytes().decodeToString() }

    /** The card list in the app. The app itself could have a newer one by now. */
    private val index = json.decodeFromString<CardIndex>(bundled("index.json"))

    private fun card(id: String): Card = checkNotNull(index.card(id)) { "$id isn't in the list" }

    private fun newFolder() = File(app.cacheDir, "test-${System.nanoTime()}").also { folders += it }

    /** Nothing is loaded in it yet. [answer] can stand in for a server, or fail like one. */
    private fun pictures(
        folder: File = newFolder(),
        answer: (Interceptor.Chain) -> Response = { it.proceed(it.request()) },
    ): CardPictures {
        val client =
            OkHttpClient
                .Builder()
                .addInterceptor { chain ->
                    asked += chain.request().url.toString()
                    answer(chain)
                }.build()
        return CardPictures(
            DrawingLists(app.assets::open, File(folder, "art"), client) { json.decodeFromString<FrameList>(it) },
            PartStore(File(folder, "textures"), GameServers(client)),
            { loadArt(app, it, whole = true) },
            scope,
        )
    }

    @After
    fun tidy() {
        scope.cancel()
        folders.forEach { it.deleteRecursively() }
    }

    /** Puts pictures next to each other, on a color that none of them have. */
    private fun sheet(
        pictures: List<Bitmap>,
        name: String,
    ) {
        val width = pictures.first().width
        val height = pictures.first().height
        val sheet = Bitmap.createBitmap(ACROSS * width, (pictures.size + ACROSS - 1) / ACROSS * height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(sheet)
        canvas.drawColor(Color.rgb(245, 230, 200))
        pictures.forEachIndexed { i, picture -> canvas.drawBitmap(picture, i % ACROSS * width.toFloat(), i / ACROSS * height.toFloat(), null) }
        Phone.save(sheet, name)
    }

    private val box = CardBox.of("MINION")

    private fun Bitmap.at(
        x: Float,
        z: Float,
    ): Int = getPixel(((x - box.left) / box.width * width).toInt(), ((1 - (z - box.bottom) / box.height) * height).toInt())

    @Test
    fun everythingThatACardCanHave() =
        runBlocking {
            val pictures = pictures()
            val start = System.nanoTime()
            val drawn = NORMAL.map { async { pictures.draw(card(it), index, WIDTH) } }.awaitAll()
            Phone.report("${drawn.size} whole cards in ${(System.nanoTime() - start) / 1_000_000} ms with ${asked.size} downloads")
            sheet(drawn, "40-whole-cards-large")
            Phone.report(NORMAL.zip(drawn).joinToString { (id, picture) -> "$id ${squares(picture)}" })
            for ((id, picture) in NORMAL zip drawn) {
                assertEquals(id, listOf(WIDTH, Math.round(WIDTH / CardBox.RATIO)), listOf(picture.width, picture.height))
                assertEquals("$id has something in the corner", 0, picture.getPixel(0, 0))
                assertEquals("$id has a hole", 255, Color.alpha(picture.at(0f, 0.3f)))
            }
        }

    @Test
    fun withoutBlizzardsServersThereIsAReadyMadePicture() =
        runBlocking {
            val broken = pictures { throw IOException("No connection") }
            val loader =
                ImageLoader
                    .Builder(app)
                    .components {
                        add(OkHttpNetworkFetcherFactory())
                        add(WholeCardFetcher.Factory { broken })
                    }.build()

            suspend fun load(id: String) = loader.execute(ImageRequest.Builder(app).data(WholeCard(card(id), index)).size(WIDTH).build())
            val image = checkNotNull(load("EX1_562").image)
            assertTrue("${image.width}", image.width > 100)
            assertTrue(asked.isNotEmpty())
            // If there is none either, it says why the card couldn't be drawn.
            val nothing = load("HERO_01a") as? ErrorResult
            Phone.report("Without a connection to Blizzard, a hero skin gives ${nothing?.throwable}")
            loader.shutdown()
        }

    @Test
    fun cardsOfEveryKindAndClass() =
        runBlocking {
            val pictures = pictures()
            val some = index.cards.groupBy { it.face(CardLook()).kind to it.classes }.values.map { it.first() }
            val start = System.nanoTime()
            val results = some.map { card -> async { card.id to runCatching { pictures.draw(card, index, 240) } } }.awaitAll()
            Phone.report("${some.size} small whole cards in ${(System.nanoTime() - start) / 1_000_000} ms with ${asked.size} downloads")
            assertEquals(emptyList<String>(), results.filter { it.second.isFailure }.map { "${it.first}: ${it.second}" })
        }

    @RequiresApi(Build.VERSION_CODES.TIRAMISU)
    private fun draw(painter: Painter): Bitmap {
        val (width, height) = painter.intrinsicSize
        val picture = Picture()
        val canvas = androidx.compose.ui.graphics.Canvas(picture.beginRecording(WIDTH, (WIDTH / width * height).toInt()))
        val size = Size(picture.width.toFloat(), picture.height.toFloat())
        CanvasDrawScope().draw(Density(1f), LayoutDirection.Ltr, canvas, size) { paint(painter) }
        picture.endRecording()
        return Bitmap.createBitmap(picture, picture.width, picture.height, Bitmap.Config.ARGB_8888)
    }

    private fun DrawScope.paint(painter: Painter) = with(painter) { draw(size) }

    @Test
    @SdkSuppress(minSdkVersion = Build.VERSION_CODES.TIRAMISU)
    fun goldenCards() =
        runBlocking {
            val pictures = pictures()
            val drawn =
                GOLDEN.map { id ->
                    val frame = pictures.goldenFrame(card(id), index, 600)
                    // The art can be seen where the opening is, and nothing can where neither of them is.
                    assertEquals(id, listOf(0, 255), listOf(frame.picture, frame.opening).map { if (Color.alpha(it.at(0f, 0.6f)) > 100) 255 else 0 })
                    assertEquals(id, listOf(0, 0), listOf(frame.picture.getPixel(0, 0), frame.opening.getPixel(0, 0)))
                    val across = frame.art.width() * box.width
                    assertEquals("$id: the art is square", across, frame.art.height() * box.height, 0.03f)
                    assertTrue("$id: $across", across in 1.2f..1.9f)
                    val art = LookPainter(app.art.load(card(id), ArtVersion.GOLDEN, index).getOrThrow(), withBars = true)
                    art.seconds = 1.0
                    draw(GoldenCardPainter(art, frame))
                }
            sheet(drawn, "41-golden-cards-large")
        }

    @Test
    fun whatWasLoadedOnceStaysOnThePhone() =
        runBlocking {
            val folder = newFolder()
            pictures(folder).draw(card("EX1_562"), index, WIDTH)
            assertTrue(asked.isNotEmpty())
            asked.clear()
            pictures(folder).draw(card("EX1_562"), index, WIDTH)
            assertEquals(emptyList<String>(), asked)
        }

    @Test
    fun aCardThatCouldntLoadCanBeTriedAgain() =
        runBlocking {
            var online = false
            val pictures = pictures { if (online) it.proceed(it.request()) else throw IOException("No connection") }
            assertTrue(runCatching { pictures.draw(card("EX1_562"), index, WIDTH) }.exceptionOrNull() is IOException)
            online = true
            pictures.draw(card("EX1_562"), index, WIDTH)
            Unit
        }

    @Test
    fun theListKnowsEveryCard() {
        val list = json.decodeFromString<FrameList>(bundled("art/frames.json"))
        for (card in index.cards) {
            val face = card.face(list.look(card.id))
            for (golden in listOf(false, true)) {
                if (golden && !card.hasGoldenFrame) continue
                for (layer in list.layers(face, golden)) {
                    layer.textures.forEach(list::texture)
                    if (layer.mesh >= 0) list.mesh(layer.mesh)
                }
                val texts = list.frame(face.kind, golden).texts
                val missing = (face.texts.keys - texts.keys).filter { it != "name" || face.kind != "SKIN" }
                assertEquals("${card.id} has texts without a place", emptyList<String>(), missing)
            }
        }
    }

    private companion object {
        const val WIDTH = 300
        const val ACROSS = 4

        /** The dragon, two types, runes, two classes, all the banners, and every kind of frame. */
        val NORMAL =
            listOf(
                "EX1_562",
                "BE_781",
                "BE_283",
                "DEEP_027",
                "WORK_007",
                "JAIL_735",
                "CFM_621",
                "FIR_907",
                "BE_227",
                "CATA_190h",
                "HERO_01a",
                "END_028",
            )
        val GOLDEN = listOf("EX1_562", "CS2_029", "BE_227", "FIR_907", "SC_754", "BE_012", "DEEP_027", "BE_283")
    }
}
