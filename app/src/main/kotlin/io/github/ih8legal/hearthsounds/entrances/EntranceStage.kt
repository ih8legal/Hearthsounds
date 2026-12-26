package io.github.ih8legal.hearthsounds.entrances

import android.opengl.GLES30
import android.opengl.GLUtils
import android.view.Surface
import io.github.ih8legal.hearthsounds.cards.CardBox
import io.github.ih8legal.hearthsounds.cards.GlContext
import io.github.ih8legal.hearthsounds.cards.checkGl
import io.github.ih8legal.hearthsounds.cards.glName
import io.github.ih8legal.hearthsounds.models.GlProgram
import io.github.ih8legal.hearthsounds.models.GlThings
import io.github.ih8legal.hearthsounds.models.ModelMesh
import io.github.ih8legal.hearthsounds.models.ModelPoints
import io.github.ih8legal.hearthsounds.models.ModelProgram
import io.github.ih8legal.hearthsounds.models.ModelThing
import java.nio.ByteBuffer
import java.nio.ByteOrder

/**
 * Paints how a card comes into play on a part of the screen, which can be seen through where nothing is. It belongs to the
 * thread that makes it.
 */
internal class EntranceStage(
    window: Surface,
    private val scene: EntranceScene,
) {
    private val gl = GlContext(window, isDeep = true)
    private val show = EntranceShow(scene.entrance)
    private val things: GlThings
    private val painted: List<PaintedThing>
    private val squares: Squares
    private val minion: Minion

    /** Everything from here on can be seen through, so the minion comes right before that. */
    private val firstClear = scene.entrance.things.indexOfFirst { it.blend != null }.let { if (it < 0) scene.entrance.things.size else it }

    /** For the picture that is painted now. */
    private var moment = 0.0
    private var view = floatArrayOf(1f, 0f, 1f, 0f)
    private var last: PaintedThing? = null
    private var hasMinion = false
    private val painter = Painter()

    init {
        try {
            things = GlThings(scene.textures, scene.meshes + SQUARES)
            io.github.ih8legal.hearthsounds.Moves.say("stage: textures")
            painted = scene.entrance.things.map(::PaintedThing)
            io.github.ih8legal.hearthsounds.Moves.say("stage: programs")
            squares = Squares()
            minion = Minion()
            io.github.ih8legal.hearthsounds.Moves.say("stage: minion")
            rehearse()
            checkGl()
            io.github.ih8legal.hearthsounds.Moves.say("stage: rehearsed")
        } catch (e: IllegalStateException) {
            gl.close()
            throw e
        }
    }

    /** Paints everything once where nobody sees it. A phone needs longer for the first time, and this isn't the time for that. */
    private fun rehearse() {
        GLES30.glViewport(0, 0, 1, 1)
        things.begin()
        minion.paint(HERE)
        for ((i, thing) in painted.withIndex()) {
            if (thing.mesh == null) painter.squares(i, FloatArray(4 * EntrancePainter.CORNER), 1) else painter.mesh(i, HERE, WHITE)
        }
        things.end()
        GLES30.glFinish()
        clear()
        gl.show()
    }

    private fun clear() {
        GLES30.glClearColor(0f, 0f, 0f, 0f)
        GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT or GLES30.GL_DEPTH_BUFFER_BIT)
    }

    /**
     * Shows a moment. They have to come one after the other.
     *
     * @param width of the window, in pixels
     * @param middle where the minion lands in the window, both from 0 to 1 and from its lower left corner
     */
    fun draw(
        width: Int,
        height: Int,
        middle: Pair<Float, Float>,
        moment: Double,
    ) {
        show.goTo(moment)
        this.moment = moment
        view = floatArrayOf(2 / WIDE, middle.first * 2 - 1, 2 / WIDE * width / height, middle.second * 2 - 1)
        last = null
        hasMinion = false
        GLES30.glViewport(0, 0, width, height)
        clear()
        things.begin()
        show.paint(painter)
        paintMinion()
        things.end()
        checkGl()
        gl.show()
    }

    private fun paintMinion() {
        if (hasMinion) return
        hasMinion = true
        if (scene.entrance.card.isThere(moment)) minion.paint(scene.entrance.card.place(moment))
        last = null
    }

    fun close() = gl.close()

    private inner class Painter : EntrancePainter {
        override fun mesh(
            thing: Int,
            place: FloatArray,
            tone: FloatArray,
        ) {
            val painted = begin(thing)
            painted.place(place, tone)
            painted.draw()
        }

        override fun squares(
            thing: Int,
            corners: FloatArray,
            count: Int,
        ) {
            begin(thing).place(HERE, WHITE)
            squares.draw(corners, count)
        }

        private fun begin(thing: Int): PaintedThing {
            if (thing >= firstClear) paintMinion()
            val next = painted[thing]
            // Particles that are meshes are painted one by one, but they only differ in their places and colors.
            if (last !== next) next.begin()
            last = next
            return next
        }
    }

    private inner class PaintedThing(
        val about: EntranceThing,
    ) {
        val mesh = about.mesh
        private val paints = things.paints(about.paint)
        private val program = things.program(paints, hasBones = about.bones != null)
        private val points = mesh?.let { things.mesh(it) }

        /** The other side of a square is the same one. */
        private val cull = if (mesh == null) 0 else about.cull

        fun begin() {
            program.use()
            program.set("view", view)
            program.set("near", NEAR)
            things.fill(program, paints, moment, moment)
            about.bones?.let { bones ->
                val rows = FloatArray(bones.size * ROWS)
                bones.forEachIndexed { i, bone -> bone?.at(moment)?.copyInto(rows, i * ROWS) }
                program.set("bones", rows)
                GLES30.glUniform1i(program.place("held"), points?.holders?.last() ?: 0)
            }
            things.mix(about.blend, cull, shows = !about.paint.cuts, isFlat = about.flat)
        }

        fun place(
            place: FloatArray,
            tone: FloatArray,
        ) {
            for (row in 0 until 3) program.set("place$row", place.copyOfRange(row * 4, row * 4 + 4))
            program.set("tone", tone)
        }

        fun draw() {
            if (mesh != null && points != null) things.draw(mesh, points, about.piece)
        }
    }

    /** All squares of a thing at once. They are other ones for each picture. */
    private inner class Squares {
        private val name = glName(GLES30::glGenVertexArrays)
        private val points = glName(GLES30::glGenBuffers)
        private var bytes = room(FEW)

        init {
            GLES30.glBindVertexArray(name)
            GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, points)
            var start = 0
            for ((place, count) in listOf(GlThings.AT to 3, GlThings.UV to 2, GlThings.TINT to 4)) {
                GLES30.glEnableVertexAttribArray(place)
                GLES30.glVertexAttribPointer(place, count, GLES30.GL_FLOAT, false, EntrancePainter.CORNER * 4, start)
                start += count * 4
            }
            val corners = ByteBuffer.allocateDirect(MOST * CORNERS.size * 2).order(ByteOrder.nativeOrder())
            for (i in 0 until MOST) for (corner in CORNERS) corners.putShort((i * 4 + corner).toShort())
            corners.flip()
            GLES30.glBindBuffer(GLES30.GL_ELEMENT_ARRAY_BUFFER, glName(GLES30::glGenBuffers))
            GLES30.glBufferData(GLES30.GL_ELEMENT_ARRAY_BUFFER, corners.remaining(), corners, GLES30.GL_STATIC_DRAW)
            GLES30.glBindVertexArray(0)
        }

        private fun room(squares: Int) = ByteBuffer.allocateDirect(squares * 4 * EntrancePainter.CORNER * 4).order(ByteOrder.nativeOrder())

        fun draw(
            corners: FloatArray,
            count: Int,
        ) {
            val shown = count.coerceAtMost(MOST)
            val size = shown * 4 * EntrancePainter.CORNER
            if (bytes.capacity() < size * 4) bytes = room((shown * 2).coerceAtMost(MOST))
            bytes.asFloatBuffer().put(corners, 0, size)
            GLES30.glBindVertexArray(name)
            GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, points)
            GLES30.glBufferData(GLES30.GL_ARRAY_BUFFER, size * 4, bytes, GLES30.GL_STREAM_DRAW)
            GLES30.glDrawElements(GLES30.GL_TRIANGLES, shown * CORNERS.size, GLES30.GL_UNSIGNED_SHORT, 0)
        }
    }

    /** What the card looks like on the board. */
    private inner class Minion {
        private val program = GlProgram(ModelProgram.VERTEX, PICTURE)
        private val picture = glName(GLES30::glGenTextures)

        init {
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, picture)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, GLES30.GL_CLAMP_TO_EDGE)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, GLES30.GL_CLAMP_TO_EDGE)
            GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_LINEAR_MIPMAP_LINEAR)
            GLUtils.texImage2D(GLES30.GL_TEXTURE_2D, 0, scene.minion, 0)
            GLES30.glGenerateMipmap(GLES30.GL_TEXTURE_2D)
        }

        fun paint(place: FloatArray) {
            program.use()
            // The square is ten units wide and high, and its middle is where the picture's middle isn't.
            val (right, up) = with(CardBox.TOKEN) { left + width / 2 to bottom + height / 2 }
            for (row in 0 until 3) {
                val (x, y, z, there) = place.copyOfRange(row * 4, row * 4 + 4)
                val moved = there + (x * right + z * up) * MINION
                program.set("place$row", floatArrayOf(x * CardBox.TOKEN.width / 10 * MINION, y, z * CardBox.TOKEN.height / 10 * MINION, moved))
            }
            program.set("view", view)
            program.set("near", NEAR)
            program.set("tone", WHITE)
            program.texture("picture", 0, picture)
            GLES30.glUniform4i(program.place("tape"), 0, 1, 1, 1)
            things.mix(READY_COLORS, cull = 0, shows = true, isFlat = false)
            things.draw(EntranceThing.FLAT_SQUARE, things.mesh(EntranceThing.FLAT_SQUARE), 0)
        }
    }

    companion object {
        /** How many units of the game's board fit next to each other. */
        const val WIDE = 8f

        /** The game's camera is 32 units above the board, and looks almost straight down. */
        private val NEAR = floatArrayOf(1 / 32f)

        /** How large minions are in these scenes, compared with what they are made of. */
        private const val MINION = 0.92f

        private const val ROWS = 12
        private const val FEW = 256

        /** There are no larger numbers for the corners. */
        private const val MOST = 65536 / 4
        private val CORNERS = intArrayOf(0, 1, 2, 2, 1, 3)
        private val WHITE = floatArrayOf(1f, 1f, 1f, 1f)
        private val HERE = floatArrayOf(1f, 0f, 0f, 0f, 0f, 1f, 0f, 0f, 0f, 0f, 1f, 0f)

        /** How to paint what has its alpha in its colors already, with Unity's numbers. */
        private val READY_COLORS = listOf(1, 10, 1, 10)

        private const val PICTURE = """#version 300 es
precision highp float;
uniform sampler2D picture;
in vec2 a;
out vec4 o;
void main() {
    o = texture(picture, vec2(1.0 - a.x, a.y));
    if (o.a < 0.02) discard;
}
"""

        /** The meshes that no file has, because everything that is made with Unity knows them. */
        private val SQUARES: Map<Int, ModelPoints> by lazy {
            mapOf(
                // Right and up, and then the place on the texture.
                EntranceThing.SQUARE to square(0.5f, isFlat = false),
                EntranceThing.FLAT_SQUARE to square(5f, isFlat = true),
            )
        }

        private fun square(
            half: Float,
            isFlat: Boolean,
        ): ModelPoints {
            val points = ByteBuffer.allocateDirect(4 * POINT).order(ByteOrder.nativeOrder())
            for (up in 0..1) {
                for (right in 0..1) {
                    val (x, y) = (right * 2 - 1) * half to (up * 2 - 1) * half
                    val numbers =
                        if (isFlat) {
                            floatArrayOf(x, 0f, y, 1f - right, 1f - up, 0f, 1f, 0f)
                        } else {
                            floatArrayOf(x, y, 0f, right.toFloat(), up.toFloat(), 0f, 0f, -1f)
                        }
                    numbers.forEach(points::putFloat)
                }
            }
            points.flip()
            val corners = ByteBuffer.allocateDirect(FRONT.size * 2).order(ByteOrder.nativeOrder())
            for (corner in FRONT) corners.putShort(corner.toShort())
            corners.flip()
            val mesh =
                ModelMesh(
                    points = listOf(0, 0, 4 * POINT, 4),
                    corners = listOf(0, 0, 2),
                    pieces = listOf(listOf(0, FRONT.size)),
                    at = listOf(0, 4, POINT),
                    uv = listOf(12, 4, POINT),
                    normal = listOf(20, 4, POINT),
                )
            return ModelPoints(mesh, points, corners)
        }

        /** Seen from the front, they go around like a clock. */
        private val FRONT = intArrayOf(0, 2, 1, 1, 2, 3)

        /** The bytes for one point: its place, the one on the texture, and which way it faces. */
        private const val POINT = 32
    }
}
