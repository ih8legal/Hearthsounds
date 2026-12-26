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
import io.github.ih8legal.hearthsounds.cards.DiamondFrame
import io.github.ih8legal.hearthsounds.cards.LoadedPixels
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.models.DiamondScene
import io.github.ih8legal.hearthsounds.models.DiamondStage
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import org.junit.Test
import org.junit.runner.RunWith
import java.nio.ByteBuffer

/** Scratch: on which diamond cards what is behind the scene can be seen. */
@RunWith(AndroidJUnit4::class)
class BackdropTest {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
    private val json = Json { ignoreUnknownKeys = true }
    private val index = json.decodeFromString<CardIndex>(app.assets.open("index.json").use { it.readBytes().decodeToString() })

    private fun ImageReader.next(): Bitmap {
        val end = SystemClock.uptimeMillis() + 10_000
        while (SystemClock.uptimeMillis() < end) {
            val image = acquireNextImage()
            if (image == null) {
                Thread.sleep(5)
                continue
            }
            return image.use {
                val plane = it.planes.single()
                val all = Bitmap.createBitmap(plane.rowStride / plane.pixelStride, height, Bitmap.Config.ARGB_8888)
                val pixels = ByteBuffer.allocate(plane.rowStride * height)
                pixels.duplicate().put(plane.buffer)
                all.copyPixelsFromBuffer(pixels)
                Bitmap.createBitmap(all, 0, 0, width, height)
            }
        }
        throw AssertionError("Nothing was drawn")
    }

    private fun high(width: Int) = Math.round(width / CardBox.RATIO)

    private fun draw(
        scene: DiamondScene,
        width: Int,
        shares: List<Double>,
    ): List<Bitmap> {
        val reader = ImageReader.newInstance(width, high(width), PixelFormat.RGBA_8888, 2)
        val stage = DiamondStage(reader.surface, scene)
        val out =
            shares.map {
                stage.draw(width, high(width), scene.model.length * it, 1.0)
                reader.next()
            }
        stage.close()
        reader.close()
        return out
    }

    private fun DiamondScene.with(frame: DiamondFrame) = DiamondScene(model, frame, textures, meshes)

    private fun magenta(scene: DiamondScene): LoadedPixels {
        val any = scene.textures.values.minBy { it.source.width * it.source.height }.source
        val bytes = ByteBuffer.allocateDirect(any.width * any.height * 4)
        repeat(any.width * any.height) { bytes.put(-1).put(0).put(-1).put(-1) }
        bytes.rewind()
        return LoadedPixels(any, bytes)
    }

    @Test
    fun largePictures() =
        runBlocking {
            for ((k, ids) in LOOK.chunked(12).withIndex()) {
                val sheet = Bitmap.createBitmap(4 * LARGE, 3 * high(LARGE), Bitmap.Config.ARGB_8888)
                val canvas = Canvas(sheet)
                canvas.drawColor(Color.rgb(245, 230, 200))
                ids.forEachIndexed { i, id ->
                    val card = checkNotNull(index.card(id.removeSuffix("+")))
                    var scene = app.diamonds.load(card, index, LARGE)
                    if (id.endsWith("+")) {
                        scene = scene.with(DiamondFrame(app.cards.diamondFrame(card, index, LARGE, magenta(scene), null, null).behind, scene.frame.front, scene.frame.window))
                    }
                    canvas.drawBitmap(draw(scene, LARGE, listOf(0.02)).single(), i % 4 * LARGE.toFloat(), i / 4 * high(LARGE).toFloat(), null)
                }
                Phone.save(sheet, "82-behind-$k-large")
            }
        }

    private companion object {
        const val LARGE = 600
        val LOOK =
            listOf("GDB_304", "GDB_304+", "EDR_526", "EDR_526+", "ETC_080", "ETC_080+", "CATA_213", "CATA_213+", "BE_004", "BE_004+", "RLK_924", "RLK_924+") +
                listOf("EDR_853", "EDR_853+", "CATA_470", "CATA_470+", "GDB_455", "GDB_455+", "BE_259", "BE_259+", "AV_143", "AV_284", "VAC_446", "VAC_446+")
    }
}
