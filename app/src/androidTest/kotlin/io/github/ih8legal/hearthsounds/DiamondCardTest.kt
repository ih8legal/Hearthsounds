package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.PixelFormat
import android.media.ImageReader
import android.os.SystemClock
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
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Draws diamond cards with what is in the game's files on Blizzard's servers. */
@RunWith(AndroidJUnit4::class)
class DiamondCardTest {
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
                all.copyPixelsFromBuffer(plane.buffer)
                Bitmap.createBitmap(all, 0, 0, width, height)
            }
        }
        throw AssertionError("Nothing was drawn")
    }

    @Test
    fun scenesOnTheirCards() =
        runBlocking {
            val height = Math.round(WIDTH / CardBox.RATIO)
            val sheet = Bitmap.createBitmap(MOMENTS.size * WIDTH, CARDS.size * height, Bitmap.Config.ARGB_8888)
            val canvas = Canvas(sheet)
            canvas.drawColor(Color.rgb(245, 230, 200)) // None of them have this color.
            val looks = mutableMapOf<String, String>()
            for ((row, id) in CARDS.withIndex()) {
                val start = System.nanoTime()
                val scene = app.diamonds.load(checkNotNull(index.card(id)), index, 600)
                val loaded = System.nanoTime()
                val reader = ImageReader.newInstance(WIDTH, height, PixelFormat.RGBA_8888, 2)
                val stage = DiamondStage(reader.surface, scene)
                var drawn = 0L
                for ((column, share) in MOMENTS.withIndex()) {
                    assertTrue(id, stage.draw(WIDTH, height, scene.model.length * share, 1.0 + column))
                    if (column == 0) drawn = System.nanoTime()
                    val picture = reader.next()
                    assertEquals("$id has something in the corner", 0, picture.getPixel(0, 0))
                    assertEquals("$id has a hole", 255, Color.alpha(picture.getPixel(WIDTH / 2, height / 3)))
                    canvas.drawBitmap(picture, column * WIDTH.toFloat(), row * height.toFloat(), null)
                    if (column == 1) looks[id] = squares(picture)
                }
                stage.close()
                reader.close()
                Phone.report("The scene of $id was loaded in ${(loaded - start) / 1_000_000} ms and drawn in ${(drawn - loaded) / 1_000_000} ms")
            }
            Phone.save(sheet, "45-diamond-cards-large")
            Phone.report("Diamond cards look like $looks")
        }

    private companion object {
        const val WIDTH = 300
        val MOMENTS = listOf(0.05, 0.4, 0.8)

        /** With a look, with a flow map, without anything special, and with every kind of mesh of its own. */
        val CARDS = listOf("TIME_609", "BE_259", "FP1_030", "DMF_188", "SW_081", "ULD_003")
    }
}
