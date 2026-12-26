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
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.models.DiamondScene
import io.github.ih8legal.hearthsounds.models.DiamondStage
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import org.junit.Test
import org.junit.runner.RunWith
import java.nio.ByteBuffer

/** Scratch: on which diamond cards the color behind the scene can be seen. */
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

    private fun draw(
        scene: DiamondScene,
        shares: List<Double>,
    ): List<Bitmap> {
        val reader = ImageReader.newInstance(WIDTH, HEIGHT, PixelFormat.RGBA_8888, 2)
        val stage = DiamondStage(reader.surface, scene)
        val out =
            shares.map {
                stage.draw(WIDTH, HEIGHT, scene.model.length * it, 1.0)
                reader.next()
            }
        stage.close()
        reader.close()
        return out
    }

    @Test
    fun whereItCanBeSeen() =
        runBlocking {
            val found = mutableListOf<Triple<Int, String, List<Bitmap>>>()
            val seen = mutableSetOf<String>()
            for (card in index.cards.filter { ArtVersion.DIAMOND in ArtVersion.of(it) }) {
                val scene = runCatching { app.diamonds.load(card, index, WIDTH) }.getOrElse {
                    Phone.report("ODD ${card.id} $it")
                    null
                } ?: continue
                val behind = scene.frame.behind
                val pixels = IntArray(behind.width * behind.height)
                behind.getPixels(pixels, 0, behind.width, 0, 0, behind.width, behind.height)
                val visible = pixels.count { Color.alpha(it) > 250 }
                val magenta = Bitmap.createBitmap(IntArray(pixels.size) { if (Color.alpha(pixels[it]) > 250) Color.MAGENTA else 0 }, behind.width, behind.height, Bitmap.Config.ARGB_8888)
                val changed = DiamondScene(scene.model, DiamondFrame(magenta, scene.frame.front, scene.frame.window), scene.textures, scene.meshes)
                val drawn = draw(changed, listOf(0.02, 0.6))
                val counts =
                    drawn.map { picture ->
                        val own = IntArray(WIDTH * HEIGHT)
                        picture.getPixels(own, 0, WIDTH, 0, 0, WIDTH, HEIGHT)
                        own.count { Color.red(it) > 200 && Color.blue(it) > 200 && Color.green(it) < 60 && Color.alpha(it) > 250 }
                    }
                Phone.report("SEEN ${card.id} ${card.name}: $counts of $visible, backdrop ${scene.model.backdrop}, plane ${scene.model.plane}")
                if (counts.max() > 60) found += Triple(counts.max(), card.id, drawn + draw(scene, listOf(0.02, 0.6)))
            }
            for ((k, part) in found.sortedByDescending { it.first }.take(36).chunked(12).withIndex()) {
                val sheet = Bitmap.createBitmap(8 * WIDTH, 6 * HEIGHT, Bitmap.Config.ARGB_8888)
                val canvas = Canvas(sheet)
                canvas.drawColor(Color.rgb(245, 230, 200))
                part.forEachIndexed { i, (_, _, pictures) ->
                    pictures.forEachIndexed { j, picture -> canvas.drawBitmap(picture, (i % 2 * 4 + j) * WIDTH.toFloat(), i / 2 * HEIGHT.toFloat(), null) }
                }
                Phone.report("SHEET $k ${part.map { it.second to it.first }}")
                Phone.save(sheet, "80-backdrop-$k-large")
            }
        }

    private companion object {
        const val WIDTH = 300
        val HEIGHT = Math.round(WIDTH / CardBox.RATIO)
    }
}
