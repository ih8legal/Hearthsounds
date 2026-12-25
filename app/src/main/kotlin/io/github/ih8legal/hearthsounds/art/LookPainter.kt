package io.github.ih8legal.hearthsounds.art

import android.graphics.BitmapShader
import android.graphics.Paint
import android.graphics.RuntimeShader
import android.graphics.Shader.TileMode
import android.os.Build
import androidx.annotation.ChecksSdkIntAtLeast
import androidx.annotation.RequiresApi
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.painter.Painter

/** Android can only run the program that draws golden and signature art since version 13. */
@get:ChecksSdkIntAtLeast(api = Build.VERSION_CODES.TIRAMISU)
val canDrawLooks: Boolean get() = Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU

/** Draws golden or signature art as it is after a number of [seconds]. */
@RequiresApi(Build.VERSION_CODES.TIRAMISU)
class LookPainter(
    val art: LoadedLook,
) : Painter() {
    var seconds by mutableDoubleStateOf(0.0)

    private val program =
        LookShader(art.look) { texture ->
            val source = art.textures.getValue(texture).source
            source.width to source.height
        }

    private val shader =
        RuntimeShader(program.source).apply {
            for ((name, texture) in program.textures) setInputBuffer(name, art.textures.getValue(texture).shader())
        }

    private val paint = Paint().also { it.shader = shader }

    private val main = art.textures.getValue(art.look.main).source

    // The picture is always meant to be square, also where the game has squeezed it into a texture that isn't.
    private val left = art.inside.left.toFloat() / main.width
    private val top = art.inside.top.toFloat() / main.height
    private val width = (art.inside.right - art.inside.left).toFloat() / main.width
    private val height = (art.inside.bottom - art.inside.top).toFloat() / main.height

    override val intrinsicSize = Size(width * SIDE, height * SIDE)

    override fun DrawScope.onDraw() {
        // Up is up for the game, but down on a screen.
        shader.setFloatUniform("window", floatArrayOf(left, 1 - top, width / size.width, -height / size.height))
        for ((name, numbers) in program.numbers(seconds)) shader.setFloatUniform(name, numbers)
        drawIntoCanvas { it.nativeCanvas.drawRect(0f, 0f, size.width, size.height, paint) }
    }

    private fun LoadedTexture.shader(): BitmapShader {
        fun mode(tiles: Boolean) = if (tiles) TileMode.REPEAT else TileMode.CLAMP
        return BitmapShader(pixels, mode(source.tilesAcross), mode(source.tilesUp)).apply {
            filterMode = BitmapShader.FILTER_MODE_LINEAR
        }
    }

    private companion object {
        const val SIDE = 512
    }
}
