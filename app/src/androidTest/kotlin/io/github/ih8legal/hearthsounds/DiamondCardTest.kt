package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.PixelFormat
import android.media.ImageReader
import android.os.SystemClock
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.cards.GlContext
import io.github.ih8legal.hearthsounds.cards.glProgram
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.models.DiamondStage
import io.github.ih8legal.hearthsounds.models.ModelList
import io.github.ih8legal.hearthsounds.models.ModelProgram
import io.github.ih8legal.hearthsounds.ui.CardView
import io.github.ih8legal.hearthsounds.ui.MovingArt
import io.github.ih8legal.hearthsounds.ui.movingArt
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.nio.ByteBuffer

/** Draws diamond cards with what is in the game's files on Blizzard's servers. */
@RunWith(AndroidJUnit4::class)
class DiamondCardTest {
    @get:Rule
    val compose = createAndroidComposeRule<ComponentActivity>()

    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
    private val json = Json { ignoreUnknownKeys = true }

    private fun bundled(name: String): String = app.assets.open(name).use { it.readBytes().decodeToString() }

    private val index = json.decodeFromString<CardIndex>(bundled("index.json"))
    private val list = json.decodeFromString<ModelList>(bundled("art/diamonds.json"))
    private val diamonds = index.cards.filter { ArtVersion.DIAMOND in ArtVersion.of(it) }

    @Test
    fun thePhoneUnderstandsTheProgramOfEveryThing() {
        assertTrue("Only ${diamonds.size}", diamonds.size > 100)
        val gl = GlContext()
        try {
            val programs =
                diamonds.flatMap { card ->
                    checkNotNull(list.model(card.id)) { "There is no scene for ${card.id}" }.things.map { thing ->
                        ModelProgram(thing.paint) { number -> list.texture(number).let { it.tilesAcross to it.tilesUp } }.fragment
                    }
                }
            val start = System.nanoTime()
            programs.toSet().forEach { glProgram(ModelProgram.VERTEX, it) }
            Phone.report("${programs.toSet().size} programs for ${diamonds.size} diamond cards in ${(System.nanoTime() - start) / 1_000_000} ms")
        } finally {
            gl.close()
        }
    }

    /** What arrives in the window that a card is drawn to. */
    private fun ImageReader.next(): Bitmap {
        val end = SystemClock.uptimeMillis() + 10_000
        while (SystemClock.uptimeMillis() < end) {
            val image = acquireNextImage()
            if (image == null) {
                Thread.sleep(10)
                continue
            }
            return image.use {
                val plane = it.planes.single()
                val all = Bitmap.createBitmap(plane.rowStride / plane.pixelStride, height, Bitmap.Config.ARGB_8888)
                // The last row can end where the picture does.
                val pixels = ByteBuffer.allocate(plane.rowStride * height)
                pixels.duplicate().put(plane.buffer)
                all.copyPixelsFromBuffer(pixels)
                Bitmap.createBitmap(all, 0, 0, width, height)
            }
        }
        throw AssertionError("Nothing was drawn")
    }

    @Test
    fun scenesOnTheirCards() =
        runBlocking {
            val height = Math.round(WIDTH / CardBox.RATIO)
            val sheet = Bitmap.createBitmap(MOMENTS.size * WIDTH, KNOWN.size * height, Bitmap.Config.ARGB_8888)
            val canvas = Canvas(sheet)
            canvas.drawColor(Color.rgb(245, 230, 200)) // None of them have this color.
            val problems = mutableListOf<String>()
            for ((row, known) in KNOWN.entries.withIndex()) {
                val (id, look) = known
                val start = System.nanoTime()
                val scene = app.diamonds.load(checkNotNull(index.card(id)), index, 600)
                val loaded = System.nanoTime()
                val reader = ImageReader.newInstance(WIDTH, height, PixelFormat.RGBA_8888, 2)
                val stage = DiamondStage(reader.surface, scene)
                var drawn = 0L
                for ((column, share) in MOMENTS.withIndex()) {
                    stage.draw(WIDTH, height, scene.model.length * share, 1.0 + column)
                    if (column == 0) drawn = System.nanoTime()
                    val picture = reader.next()
                    assertEquals("$id has something in the corner", 0, picture.getPixel(0, 0))
                    assertEquals("$id has a hole", 255, Color.alpha(picture.getPixel(WIDTH / 2, height / 3)))
                    canvas.drawBitmap(picture, column * WIDTH.toFloat(), row * height.toFloat(), null)
                    val found = squares(picture)
                    if (column == 1 && !fits(found, look)) problems += "$id:\n$found instead of\n$look"
                }
                stage.close()
                reader.close()
                Phone.report("The scene of $id was loaded in ${(loaded - start) / 1_000_000} ms and drawn in ${(drawn - loaded) / 1_000_000} ms")
            }
            Phone.save(sheet, "45-diamond-cards-large")
            assertEquals(emptyList<String>(), problems)
        }

    /** Android can take away what is on the graphics chip, and that can't be done from here. So this only says that it did. */
    @Test
    fun aSceneThatCantGoOnMakesRoomForAnotherTry() {
        var art: MovingArt? = null
        compose.setContent { art = movingArt(checkNotNull(index.card("TIME_609")), CardView.DIAMOND_CARD, index) }

        fun waitUntil(isSo: MovingArt.() -> Boolean): MovingArt {
            compose.waitUntil(WAIT_MS) { art?.isSo() == true }
            return checkNotNull(art)
        }
        val first = waitUntil { scene != null }
        assertTrue(first.loading && first.shown == null)
        first.scene?.isDrawn?.value = true
        waitUntil { shown === first.scene && !loading }
        first.scene?.isDrawn?.value = false
        val failed = waitUntil { shown == null && scene == null && !loading }
        compose.runOnUiThread(failed.retry)
        assertTrue(waitUntil { scene != null }.scene !== first.scene)
    }

    private companion object {
        const val WAIT_MS = 30_000L
        const val WIDTH = 300
        val MOMENTS = listOf(0.05, 0.4, 0.8)

        /**
         * How some of them looked at the second of these moments when someone had checked them, see [squares]. They have
         * golden looks, flow maps, something behind the scene, meshes of their own for the opening, and many things at once.
         */
        val KNOWN =
            mapOf(
                "TIME_609" to "019eega15jecddm75ejheli31hif8eh01jhdcah03iggfgi26mlkjjk34fdeedf3",
                "BE_259" to "019efga16jkmnhm75ejfjkh31fgifjg01jjffii03iggfgi26mljijk34fdffde3",
<<<<<<< HEAD
                "FP1_030" to "019effa15jb889k75a8686931d5569701haa98c03ijihhi26mkkkjk34feghde3",
                "DMF_188" to "019dega19iegcam75babcbf32bc8acc01heeegi03ihihgh26lkjjjk35geggdf4",
=======
                "FP1_030" to "019effa15jb899k75a9896931e667c701haa98c03ijihhi26mkkkjk34feghde3",
                "DMF_188" to "019dega19iegcam75babcbf32bc8acc01geeegg03hggfgh26lkjjjk35geggdf4",
>>>>>>> feat/card-slam
                "SW_081" to "019efga15jhehhm85fcacgg51c586dg01idfcdi03iggffi26mmigkl34eeggde3",
                "ULD_003" to "019efga16jdcqkm75fmdfsj31lfijgh01jjjjhi03iihghi26lljjkk34feghdf3",
            )
    }
}
