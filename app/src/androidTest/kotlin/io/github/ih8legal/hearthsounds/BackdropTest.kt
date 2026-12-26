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

    @Test
    fun whereItCanBeSeen() =
        runBlocking {
            for (card in index.cards.filter { ArtVersion.DIAMOND in ArtVersion.of(it) }) {
                val scene = runCatching { app.diamonds.load(card, index, SMALL) }.getOrElse {
                    Phone.report("ODD ${card.id} $it")
                    null
                } ?: continue
                val any = scene.textures.values.minBy { it.source.width * it.source.height }.source
                val bytes = ByteBuffer.allocateDirect(any.width * any.height * 4)
                repeat(any.width * any.height) { bytes.put(-1).put(0).put(-1).put(-1) }
                bytes.rewind()
                val marked = app.cards.diamondFrame(card, index, SMALL, LoadedPixels(any, bytes), null, null)
                val shares = listOf(0.02, 0.35, 0.65)
                val counts =
                    draw(scene.with(DiamondFrame(marked.behind, scene.frame.front, scene.frame.window)), SMALL, shares).map { picture ->
                        val own = IntArray(picture.width * picture.height)
                        picture.getPixels(own, 0, picture.width, 0, 0, picture.width, picture.height)
                        own.count { Color.red(it) > 60 && Color.blue(it) > 60 && Color.green(it) * 3 < minOf(Color.red(it), Color.blue(it)) && Color.alpha(it) > 250 }
                    }
                val plain =
                    draw(scene.with(DiamondFrame(app.cards.diamondFrame(card, index, SMALL, null, null, null).behind, scene.frame.front, scene.frame.window)), SMALL, shares).map { picture ->
                        val own = IntArray(picture.width * picture.height)
                        picture.getPixels(own, 0, picture.width, 0, 0, picture.width, picture.height)
                        own.count { Color.red(it) > 60 && Color.blue(it) > 60 && Color.green(it) * 3 < minOf(Color.red(it), Color.blue(it)) && Color.alpha(it) > 250 }
                    }
                Phone.report("SEEN ${card.id} ${card.name}: ${counts.zip(plain) { a, b -> a - b }}, backdrop ${scene.model.backdrop}, plane ${scene.model.plane}, wall ${scene.model.wall}")
            }
        }

    @Test
    fun largePictures() =
        runBlocking {
            val sheet = Bitmap.createBitmap(3 * LARGE, 3 * high(LARGE), Bitmap.Config.ARGB_8888)
            val canvas = Canvas(sheet)
            canvas.drawColor(Color.rgb(245, 230, 200))
            LOOK.forEachIndexed { i, id ->
                val card = checkNotNull(index.card(id.removeSuffix("+")))
                var scene = app.diamonds.load(card, index, LARGE)
                if (id.endsWith("+")) scene = scene.with(app.cards.diamondFrame(card, index, LARGE, null, null, null))
                canvas.drawBitmap(draw(scene, LARGE, listOf(0.02)).single(), i % 3 * LARGE.toFloat(), i / 3 * high(LARGE).toFloat(), null)
            }
            Phone.save(sheet, "81-behind-large")
        }

    private companion object {
        const val SMALL = 300
        const val LARGE = 800
        val LOOK = listOf("SW_081", "SW_448", "BAR_048", "BAR_078", "SCH_351", "EX1_298", "FP1_030", "BE_259", "BE_259+")
    }
}
