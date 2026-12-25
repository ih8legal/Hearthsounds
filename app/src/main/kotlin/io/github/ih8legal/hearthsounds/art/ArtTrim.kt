package io.github.ih8legal.hearthsounds.art

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/**
 * Finds the picture inside a card's art. Three in four pictures come with flat bars around them:
 * white, gray, black or, now and then, a color. Some old ones have ragged or round edges as well.
 *
 * It looks at a coarse grid of points, marks the flat color that reaches in from the corners, and
 * then cuts lines from the sides until hardly any of that color is left along them.
 */
object ArtTrim {
    data class Bounds(
        val left: Int,
        val top: Int,
        val right: Int,
        val bottom: Int,
    )

    private const val GRID = 128
    private const val LAST = GRID - 1

    /** A side is done when no more than this share of it is bar. Ragged edges never reach zero. */
    private const val MOST_BAR = 0.10f

    /** If less than this share of a side would remain, the picture itself is flat, so leave it alone. */
    private const val LEAST_KEPT = 0.45f

    /**
     * @param inside how many steps of the grid to go inside of a bar, past the soft edge between it and the picture
     * @param pixel the color at x, y as ARGB
     */
    fun bounds(
        width: Int,
        height: Int,
        inside: Int = 1,
        pixel: (Int, Int) -> Int,
    ): Bounds {
        val whole = Bounds(0, 0, width, height)
        val grid =
            IntArray(GRID * GRID) { i ->
                val color = pixel((i % GRID * 2 + 1) * width / (2 * GRID), (i / GRID * 2 + 1) * height / (2 * GRID))
                if (color ushr 24 < 8) WHITE else color
            }
        val bar = findBars(grid) ?: return whole
        val cut = cut(bar) ?: return whole

        fun near(line: Int) = if (line == 0) 0 else line + inside

        fun far(line: Int) = if (line == GRID) GRID else line - inside
        return Bounds(
            near(cut.left) * width / GRID,
            near(cut.top) * height / GRID,
            far(cut.right) * width / GRID,
            far(cut.bottom) * height / GRID,
        )
    }

    /** Marks the points that belong to bars, or returns null if there are none. */
    private fun findBars(grid: IntArray): BooleanArray? {
        val corners = listOf(0, LAST, LAST * GRID, LAST * GRID + LAST)
        val matches = BooleanArray(grid.size)
        var any = false
        for (corner in corners) {
            val color = grid[corner]
            val tolerance = tolerance(color)
            if (!isFlatCorner(grid, corner, tolerance)) continue
            // A colored corner can be plain sky. A bar always has the same color in two corners.
            if (!isPlain(color) && corners.count { differ(grid[it], color) <= tolerance } < 2) continue
            for (i in grid.indices) if (differ(grid[i], color) <= tolerance) matches[i] = true
            any = true
        }
        return if (any) connectedToEdge(matches) else null
    }

    private fun isFlatCorner(
        grid: IntArray,
        corner: Int,
        tolerance: Int,
    ): Boolean {
        val right = if (corner % GRID == 0) 1 else -1
        val down = if (corner / GRID == 0) GRID else -GRID
        return (0..2).all { y -> (0..2).all { x -> differ(grid[corner + x * right + y * down], grid[corner]) <= tolerance } }
    }

    /** Keeps only marked points that touch the edge through other marked points. */
    private fun connectedToEdge(marked: BooleanArray): BooleanArray {
        val found = BooleanArray(marked.size)
        val queue = IntArray(marked.size)
        var end = 0

        fun visit(i: Int) {
            if (marked[i] && !found[i]) {
                found[i] = true
                queue[end++] = i
            }
        }
        for (i in 0 until GRID) {
            visit(i)
            visit(LAST * GRID + i)
            visit(i * GRID)
            visit(i * GRID + LAST)
        }
        var next = 0
        while (next < end) {
            val i = queue[next++]
            if (i % GRID > 0) visit(i - 1)
            if (i % GRID < LAST) visit(i + 1)
            if (i >= GRID) visit(i - GRID)
            if (i < LAST * GRID) visit(i + GRID)
        }
        return found
    }

    /** Cuts the side with the most bar, one line at a time, until every side is clean enough. */
    private fun cut(bar: BooleanArray): Bounds? {
        var left = 0
        var top = 0
        var right = GRID
        var bottom = GRID

        fun row(y: Int) = (left until right).count { bar[y * GRID + it] }.toFloat() / (right - left)

        fun column(x: Int) = (top until bottom).count { bar[it * GRID + x] }.toFloat() / (bottom - top)
        while (true) {
            val shares = floatArrayOf(row(top), row(bottom - 1), column(left), column(right - 1))
            val most = shares.max()
            if (most <= MOST_BAR) return Bounds(left, top, right, bottom)
            val side = shares.indexOfFirst { it == most }
            if ((if (side < 2) bottom - top else right - left) <= GRID * LEAST_KEPT) return null
            when (side) {
                0 -> top++
                1 -> bottom--
                2 -> left++
                else -> right--
            }
        }
    }

    private const val WHITE = 0xFFFFFFFF.toInt()

    private fun red(color: Int) = color shr 16 and 0xFF

    private fun green(color: Int) = color shr 8 and 0xFF

    private fun blue(color: Int) = color and 0xFF

    private fun darkest(color: Int) = min(red(color), min(green(color), blue(color)))

    private fun brightest(color: Int) = max(red(color), max(green(color), blue(color)))

    /** Close to white, light gray or black, which are the usual colors of bars. */
    private fun isPlain(color: Int) =
        brightest(color) - darkest(color) <= 14 && (darkest(color) >= 165 || brightest(color) <= 45)

    /** Light bars vary a little. For other colors be strict, because real shadows and skies vary more. */
    private fun tolerance(color: Int) = if (isPlain(color) && darkest(color) >= 165) 8 else 4

    private fun differ(
        a: Int,
        b: Int,
    ) = max(abs(red(a) - red(b)), max(abs(green(a) - green(b)), abs(blue(a) - blue(b))))
}
