package io.github.ih8legal.hearthsounds.ui

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import kotlin.math.max
import kotlin.math.min

/** How far the full-screen art is zoomed and dragged. The art starts centered and as large as fits. */
data class ArtView(
    val zoom: Float = 1f,
    val offset: Offset = Offset.Zero,
) {
    /**
     * Zooms around [focus] and drags by [pan]. An edge of the art never comes further in than the
     * edge of the screen, and a side that is smaller than the screen stays centered.
     *
     * @param art the size of the picture itself. Only its proportions matter.
     */
    fun moved(
        screen: Size,
        art: Size,
        focus: Offset,
        pan: Offset,
        newZoom: Float,
    ): ArtView {
        val fromCenter = focus - Offset(screen.width / 2, screen.height / 2)
        val moved = fromCenter - (fromCenter - offset) * (newZoom / zoom) + pan
        val fit = min(screen.width / art.width, screen.height / art.height)
        val farX = max(0f, (art.width * fit * newZoom - screen.width) / 2)
        val farY = max(0f, (art.height * fit * newZoom - screen.height) / 2)
        return ArtView(newZoom, Offset(moved.x.coerceIn(-farX, farX), moved.y.coerceIn(-farY, farY)))
    }
}
