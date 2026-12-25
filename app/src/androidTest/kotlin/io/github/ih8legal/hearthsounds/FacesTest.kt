package io.github.ih8legal.hearthsounds

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.art.loadArt
import kotlinx.coroutines.runBlocking
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class FacesTest {
    @Test
    fun faces() =
        runBlocking {
            val context = InstrumentationRegistry.getInstrumentation().targetContext
            for ((name, ids) in SHEETS) {
                val sheet = Bitmap.createBitmap(1000, 250 * ((ids.size + 3) / 4), Bitmap.Config.ARGB_8888)
                val canvas = Canvas(sheet)
                val paint =
                    Paint().apply {
                        textSize = 24f
                        color = Color.WHITE
                        setShadowLayer(4f, 0f, 0f, Color.BLACK)
                    }
                ids.forEachIndexed { i, id ->
                    val art = loadArt(context, "https://art.hearthstonejson.com/v1/512x/$id.webp")
                    val x = i % 4 * 250
                    val y = i / 4 * 250
                    art?.let { canvas.drawBitmap(it, null, Rect(x, y, x + 250, y + 250), null) }
                    canvas.drawText("$id ${art?.width}x${art?.height}", x + 6f, y + 26f, paint)
                }
                val file = File(context.externalCacheDir, "$name.png")
                file.outputStream().use { sheet.compress(Bitmap.CompressFormat.PNG, 100, it) }
                Phone.shell("mkdir -p /sdcard/Download/shots")
                Phone.shell("cp ${file.path} /sdcard/Download/shots/$name.png")
            }
        }

    private companion object {
        val SHEETS =
            mapOf(
                "heroes" to (1..11).map { "HERO_%02d".format(it) } + "EX1_116",
                "neutral" to
                    listOf(
                        "EX1_506", "CS2_168", "EX1_050", "CS2_182", "EX1_016", "CS2_122", "EX1_015", "EX1_399",
                        "CS2_189", "EX1_508", "NEW1_021", "EX1_005", "EX1_298", "EX1_012", "CS2_222", "EX1_014",
                    ),
            )
    }
}
