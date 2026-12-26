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
                    val card = checkNotNull(index.card(id.substringBefore('@').substringBefore('#').removeSuffix("+")) ?: index.cards.firstOrNull { it.name == id.substringBefore('#') && ArtVersion.DIAMOND in ArtVersion.of(it) })
                    var scene = app.diamonds.load(card, index, LARGE)
                    if (id.endsWith("+")) {
                        scene = scene.with(DiamondFrame(app.cards.diamondFrame(card, index, LARGE, magenta(scene), null, null).behind, scene.frame.front, scene.frame.window))
                    }
                    // Twelve moments of what comes after the quiet part
                    val step = id.substringAfter('#', "").toIntOrNull()
                    val from = scene.model.idle?.get(1)?.toDouble() ?: 0.0
                    val moment = step?.let { from + (scene.model.length - from) * (it + 0.5) / 12 } ?: id.substringAfter('@', "").toDoubleOrNull()
                    val share = moment?.div(scene.model.length) ?: 0.02
                    canvas.drawBitmap(draw(scene, LARGE, listOf(share)).single(), i % 4 * LARGE.toFloat(), i / 4 * high(LARGE).toFloat(), null)
                }
                Phone.save(sheet, "82-behind-$k-large")
            }
        }

    /** Every card in a quiet moment, and in the middle of what comes after it. */
    fun allOfThem() =
        runBlocking {
            val cards = index.cards.filter { ArtVersion.DIAMOND in ArtVersion.of(it) }.distinctBy { it.name }
            for ((k, some) in cards.chunked(12).withIndex()) {
                val sheet = Bitmap.createBitmap(6 * SMALL, 4 * high(SMALL), Bitmap.Config.ARGB_8888)
                val canvas = Canvas(sheet)
                canvas.drawColor(Color.rgb(20, 26, 54))
                some.forEachIndexed { i, card ->
                    val scene = app.diamonds.load(card, index, SMALL)
                    val length = scene.model.length.toDouble()
                    val idle = scene.model.idle
                    val busy =
                        when {
                            idle == null -> length * 0.5
                            idle[0] < 0.05f -> idle[1] + (length - idle[1]) * 0.45
                            else -> idle[0] * 0.45
                        }
                    draw(scene, SMALL, listOf(0.02, busy / length)).forEachIndexed { j, picture ->
                        canvas.drawBitmap(picture, i % 3 * 2f * SMALL + j * SMALL, i / 3 * high(SMALL).toFloat(), null)
                    }
                }
                Phone.save(sheet, "83-all-${k.toString().padStart(2, '0')}-large")
                println("SHEET $k " + some.joinToString { it.id })
            }
        }

    private companion object {
        const val SMALL = 300
        const val LARGE = 600
        val LOOK =
            listOf("Setesh" to 0..11, "JAIL_721" to 0..3, "JAIL_882" to 0..3, "CATA_497" to 4..5, "GIL_820" to 4..5).flatMap { (name, some) -> some.map { "$name#$it" } }
    }
}
