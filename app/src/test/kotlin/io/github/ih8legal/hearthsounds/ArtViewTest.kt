package io.github.ih8legal.hearthsounds

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import io.github.ih8legal.hearthsounds.ui.ArtView
import org.junit.Assert.assertEquals
import org.junit.Test

class ArtViewTest {
    private val screen = Size(1080f, 2400f)
    private val square = Size(512f, 512f)
    private val middle = Offset(540f, 1200f)
    private val far = Offset(9_999f, 9_999f)

    private fun assertAt(
        x: Float,
        y: Float,
        view: ArtView,
    ) {
        assertEquals(x, view.offset.x, 0.5f)
        assertEquals(y, view.offset.y, 0.5f)
    }

    @Test
    fun `art that fits can't be dragged`() {
        assertAt(0f, 0f, ArtView().moved(screen, square, middle, far, 1f))
    }

    @Test
    fun `a side smaller than the screen stays centered`() {
        // At 2x the art is 2160 wide and 2160 high, on a screen of 1080 by 2400.
        assertAt(540f, 0f, ArtView().moved(screen, square, middle, far, 2f))
    }

    @Test
    fun `an edge of the art stops at the edge of the screen`() {
        // At 5x the art is 5400 by 5400.
        assertAt(2160f, 1500f, ArtView().moved(screen, square, middle, far, 5f))
        assertAt(-2160f, -1500f, ArtView().moved(screen, square, middle, -far, 5f))
    }

    @Test
    fun `tall art uses its own proportions`() {
        // Fits by height: 1200 by 2400 on a wide screen, so 2400 by 4800 at 2x.
        val wide = Size(2000f, 2400f)
        assertAt(200f, 1200f, ArtView().moved(wide, Size(256f, 512f), Offset(1000f, 1200f), far, 2f))
    }

    @Test
    fun `zooming keeps the point under the fingers in place`() {
        val focus = Offset(740f, 1200f)
        assertAt(-200f, 0f, ArtView().moved(screen, square, focus, Offset.Zero, 2f))
    }

    @Test
    fun `zooming back out centers the art again`() {
        val zoomed = ArtView().moved(screen, square, middle, far, 5f)
        assertAt(0f, 0f, zoomed.moved(screen, square, middle, Offset.Zero, 1f))
    }
}
