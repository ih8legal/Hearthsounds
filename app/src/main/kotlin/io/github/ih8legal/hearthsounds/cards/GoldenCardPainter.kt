package io.github.ih8legal.hearthsounds.cards

import android.os.Build
import androidx.annotation.RequiresApi
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.geometry.toRect
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import io.github.ih8legal.hearthsounds.art.LookPainter
import kotlin.math.roundToInt

/** Draws a whole golden card: its moving art, and the frame on top. */
@RequiresApi(Build.VERSION_CODES.TIRAMISU)
class GoldenCardPainter(
    private val art: LookPainter,
    private val frame: GoldenFrame,
) : Painter() {
    private val picture = frame.picture.asImageBitmap()
    private val opening = frame.opening.asImageBitmap()

    override val intrinsicSize = Size(picture.width.toFloat(), picture.height.toFloat())

    override fun DrawScope.onDraw() {
        val place = frame.art
        val corner = Offset(place.left * size.width, place.top * size.height)
        // The art is square, and sticks out where the card is round. Only what is in the opening stays.
        drawIntoCanvas { it.saveLayer(size.toRect(), Paint()) }
        translate(corner.x, corner.y) {
            with(art) { draw(Size(place.width() * size.width, place.height() * size.height)) }
        }
        fill(opening, BlendMode.DstIn)
        drawIntoCanvas { it.restore() }
        fill(picture, BlendMode.SrcOver)
    }

    private fun DrawScope.fill(
        image: ImageBitmap,
        mode: BlendMode,
    ) = drawImage(
        image,
        srcOffset = IntOffset.Zero,
        dstSize = IntSize(size.width.roundToInt(), size.height.roundToInt()),
        blendMode = mode,
        filterQuality = FilterQuality.Medium,
    )
}
