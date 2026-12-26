package io.github.ih8legal.hearthsounds.cards

import android.graphics.Bitmap
import android.opengl.GLES30
import android.opengl.GLUtils
import io.github.ih8legal.hearthsounds.art.TextureSource
import java.nio.Buffer
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** A texture on the graphics chip. */
class GlTexture(
    val name: Int,
    val bytes: Long,
    /** Pictures from Android start with their upper row, and the game's with the lowest. */
    val startsAtTop: Boolean = false,
) {
    /** Whether it was deleted to make room. */
    var isGone = false
}

/** A mesh on the graphics chip. */
class GlMesh(
    val name: Int,
    /** What its points and corners are in. */
    val buffers: List<Int>,
    val cornerKind: Int,
    val cornerSize: Int,
    /** The first corner of a piece, and how many it has. */
    val piece: (Int) -> List<Int>,
)

/** One thing to paint. The numbers mean the same as in [CardLayer]. */
class GlLayer(
    val mesh: GlMesh,
    val piece: Int,
    val at: List<Float>,
    val brush: Brush,
    val first: GlTexture? = null,
    val firstPart: List<Float> = ALL,
    val second: GlTexture? = null,
    val secondPart: List<Float> = ALL,
    val right: GlTexture? = null,
    val color: List<Float> = WHITE,
    val secondColor: List<Float> = WHITE,
    val split: Float = 0f,
    /** Whether a card has two classes, and with them two colors. */
    val halves: Boolean = right != null,
) {
    private companion object {
        val ALL = listOf(1f, 1f, 0f, 0f)
        val WHITE = listOf(1f, 1f, 1f, 1f)
    }
}

/** What the program does with a layer's textures and colors. The first ones are the same as [PartPaint]. */
enum class Brush {
    PLAIN,
    BARE,
    TWO,
    TINT,
    GEM,
    SHADOW,
    STAIN,
    CLEAR,
    ADD,

    /** Writing. It is on top of everything. */
    TEXT,

    /** Leaves a hole that lets as much light through as [TWO] would leave of the first texture. */
    HOLE,

    /** Only the shape, in white. */
    SHAPE,

    /** Can't be seen itself, and nor can what is behind it. */
    WINDOW,
    ;

    val isSeeThrough get() = this == SHADOW || this == STAIN || this == CLEAR || this == ADD || this == TEXT
}

/** The part of the game's space that a picture of a card shows. */
class CardBox private constructor(
    val left: Float,
    val bottom: Float,
    val width: Float,
) {
    val height = width / RATIO

    companion object {
        /** The width of a picture compared with its height. */
        const val RATIO = 0.714f

        /** Every kind of card fits in here with everything that sticks out of it, except for diamond cards. */
        val CARD = CardBox(-1.2f, -1.5f, 2.42f)

        /** Their frame reaches further down, and what stands out of it not as far up. */
        val DIAMOND = CardBox(-1.2f, -1.61f, 2.42f)

        /** The frames around heroes on the board are smaller. */
        private val PORTRAIT = CardBox(-1.03f, -1.13f, 2.02f)

        /** So are minions on the board. */
        val TOKEN = CardBox(-1.1f, -1.5f, 2.2f)

        fun of(kind: String): CardBox =
            when (kind) {
                CardFace.PORTRAIT -> PORTRAIT
                CardFace.TOKEN -> TOKEN
                else -> CARD
            }
    }
}

/** Paints cards with OpenGL. */
internal class CardPainter(
    private val gl: GlContext,
) {
    private val program: Int
    private val places = HashMap<String, Int>()
    private val white: GlTexture
    private var sheet: Sheet? = null

    /** A flat square, 1 wide and 1 high. */
    val square: GlMesh

    init {
        program = glProgram(VERTEX, FRAGMENT)
        white = texture(1, 1, tilesAcross = false, tilesUp = false, directBuffer(ByteArray(4) { -1 }))
        square = square()
        checkGl()
    }

    /** Has to come before anything else here, if there is more than one of these. */
    fun use() = gl.use()

    /** Lets go of every mesh and texture. */
    fun close() = gl.close()

    private fun place(name: String): Int = places.getOrPut(name) { GLES30.glGetUniformLocation(program, name) }

    private fun set(
        name: String,
        numbers: List<Float>,
        from: Int = 0,
    ) = GLES30.glUniform4f(place(name), numbers[from], numbers[from + 1], numbers[from + 2], numbers[from + 3])

    fun texture(
        source: TextureSource,
        pixels: ByteBuffer,
    ): GlTexture = texture(source.width, source.height, source.tilesAcross, source.tilesUp, pixels)

    private fun texture(
        width: Int,
        height: Int,
        tilesAcross: Boolean,
        tilesUp: Boolean,
        pixels: ByteBuffer,
    ): GlTexture =
        newTexture(tilesAcross, tilesUp, width * height, startsAtTop = false) {
            GLES30.glTexImage2D(
                GLES30.GL_TEXTURE_2D,
                0,
                GLES30.GL_RGBA8,
                width,
                height,
                0,
                GLES30.GL_RGBA,
                GLES30.GL_UNSIGNED_BYTE,
                pixels,
            )
        }

    fun texture(picture: Bitmap): GlTexture =
        newTexture(tilesAcross = false, tilesUp = false, picture.width * picture.height, startsAtTop = true) {
            GLUtils.texImage2D(GLES30.GL_TEXTURE_2D, 0, picture, 0)
        }

    private fun newTexture(
        tilesAcross: Boolean,
        tilesUp: Boolean,
        pixels: Int,
        startsAtTop: Boolean,
        fill: () -> Unit,
    ): GlTexture {
        fun edge(tiles: Boolean) = if (tiles) GLES30.GL_REPEAT else GLES30.GL_CLAMP_TO_EDGE
        val name = glName(GLES30::glGenTextures)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, name)
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, edge(tilesAcross))
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, edge(tilesUp))
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_LINEAR_MIPMAP_LINEAR)
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR)
        fill()
        GLES30.glGenerateMipmap(GLES30.GL_TEXTURE_2D)
        checkGl()
        return GlTexture(name, pixels * 4L * 4 / 3, startsAtTop) // Smaller copies take another third.
    }

    fun delete(texture: GlTexture) {
        if (!texture.isGone) GLES30.glDeleteTextures(1, intArrayOf(texture.name), 0)
        texture.isGone = true
    }

    /** A mesh from the bytes of its points and corners, just like they are in the game's files. */
    fun mesh(
        source: Mesh,
        points: ByteBuffer,
        corners: ByteBuffer,
    ): GlMesh {
        val name = glName(GLES30::glGenVertexArrays)
        GLES30.glBindVertexArray(name)
        val buffers = listOf(fill(GLES30.GL_ARRAY_BUFFER, points), fill(GLES30.GL_ELEMENT_ARRAY_BUFFER, corners))
        numbers(AT, 3, 4, source.pointSize, 0)
        for ((place, about) in listOf(UV to source.uv, UV2 to source.uv2)) {
            if (about != null) numbers(place, 2, about[1], source.pointSize, about[0])
        }
        GLES30.glBindVertexArray(0)
        checkGl()
        val kind = if (source.cornerSize == 4) GLES30.GL_UNSIGNED_INT else GLES30.GL_UNSIGNED_SHORT
        return GlMesh(name, buffers, kind, source.cornerSize, source::piece)
    }

    fun mesh(loaded: LoadedMesh): GlMesh =
        with(loaded.mesh) {
            mesh(
                source = this,
                points = directBuffer(loaded.points, pointsStart, pointCount * pointSize),
                corners = directBuffer(loaded.corners, cornersStart, cornerCount * cornerSize),
            )
        }

    fun delete(mesh: GlMesh) {
        GLES30.glDeleteVertexArrays(1, intArrayOf(mesh.name), 0)
        GLES30.glDeleteBuffers(mesh.buffers.size, mesh.buffers.toIntArray(), 0)
    }

    private fun fill(
        kind: Int,
        bytes: ByteBuffer,
    ): Int {
        val name = glName(GLES30::glGenBuffers)
        GLES30.glBindBuffer(kind, name)
        GLES30.glBufferData(kind, bytes.remaining(), bytes, GLES30.GL_STATIC_DRAW)
        return name
    }

    private fun numbers(
        place: Int,
        count: Int,
        size: Int,
        stride: Int,
        start: Int,
    ) {
        GLES30.glEnableVertexAttribArray(place)
        val kind = if (size == 4) GLES30.GL_FLOAT else GLES30.GL_HALF_FLOAT
        GLES30.glVertexAttribPointer(place, count, kind, false, stride, start)
    }

    private fun square(): GlMesh {
        val points = ByteBuffer.allocateDirect(4 * SQUARE_POINT).order(ByteOrder.nativeOrder())
        for ((x, y) in listOf(0f to 0f, 1f to 0f, 0f to 1f, 1f to 1f)) {
            for (number in listOf(x - 0.5f, y - 0.5f, 0f, x, y)) points.putFloat(number)
        }
        (points as Buffer).rewind()
        val corners = directBuffer(byteArrayOf(0, 0, 1, 0, 2, 0, 2, 0, 1, 0, 3, 0))
        val about = Mesh(listOf(0, 0, 4, SQUARE_POINT), listOf(0, 0, 2), listOf(listOf(0, 6)), uv = listOf(12, 4))
        return mesh(about, points, corners)
    }

    /**
     * Paints a card.
     *
     * @return null if one of the textures is gone by now
     */
    fun paint(
        layers: List<GlLayer>,
        box: CardBox,
        width: Int,
    ): Bitmap? {
        if (layers.any { it.first?.isGone == true || it.second?.isGone == true || it.right?.isGone == true }) return null
        val height = Math.round(width / CardBox.RATIO)
        val sheet = sheet?.takeIf { it.width == width && it.height == height } ?: newSheet(width, height)
        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, sheet.smooth)
        GLES30.glViewport(0, 0, width, height)
        GLES30.glDepthMask(true)
        GLES30.glColorMask(true, true, true, true)
        GLES30.glClearColor(0f, 0f, 0f, 0f)
        GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT or GLES30.GL_DEPTH_BUFFER_BIT)
        GLES30.glUseProgram(program)
        TEXTURES.forEachIndexed { i, name -> GLES30.glUniform1i(place(name), i) }
        // The first row of the result is the lowest one for OpenGL, but the upper one for Android. So up is down here.
        val across = 2 / box.width
        val up = -2 / box.height
        set("view", listOf(across, -across * (box.left + box.width / 2), up, -up * (box.bottom + box.height / 2)))
        layers.forEach(::paint)
        GLES30.glColorMask(true, true, true, true)
        GLES30.glBindVertexArray(0)
        val picture = sheet.read()
        checkGl()
        return picture
    }

    private fun paint(layer: GlLayer) {
        for (row in 0 until 3) set("place$row", layer.at, row * 4)
        val textures = listOf(layer.first ?: white, layer.right ?: layer.first ?: white, layer.second ?: white)
        textures.forEachIndexed { i, texture ->
            GLES30.glActiveTexture(GLES30.GL_TEXTURE0 + i)
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, texture.name)
        }
        set("firstPart", layer.firstPart.on(layer.first))
        set("secondPart", layer.secondPart.on(layer.second))
        set("color", layer.color)
        set("secondColor", layer.secondColor)
        GLES30.glUniform1f(place("split"), layer.split)
        GLES30.glUniform1i(place("halves"), if (layer.halves) 1 else 0)
        GLES30.glUniform1i(place("brush"), layer.brush.ordinal)

        enable(GLES30.GL_DEPTH_TEST, layer.brush != Brush.TEXT)
        enable(GLES30.GL_BLEND, layer.brush.isSeeThrough)
        GLES30.glDepthMask(!layer.brush.isSeeThrough)
        val shows = layer.brush != Brush.WINDOW
        GLES30.glColorMask(shows, shows, shows, shows)
        when (layer.brush) {
            Brush.SHADOW, Brush.STAIN ->
                GLES30.glBlendFuncSeparate(GLES30.GL_DST_COLOR, GLES30.GL_ZERO, GLES30.GL_ZERO, GLES30.GL_ONE)
            // The colors of the game's textures don't have their alpha in them yet, but Android's pictures do.
            Brush.CLEAR ->
                GLES30.glBlendFuncSeparate(
                    GLES30.GL_SRC_ALPHA,
                    GLES30.GL_ONE_MINUS_SRC_ALPHA,
                    GLES30.GL_ONE,
                    GLES30.GL_ONE_MINUS_SRC_ALPHA,
                )
            else -> GLES30.glBlendFunc(GLES30.GL_ONE, GLES30.GL_ONE_MINUS_SRC_ALPHA)
        }
        val (from, count) = layer.mesh.piece(layer.piece)
        GLES30.glBindVertexArray(layer.mesh.name)
        GLES30.glDrawElements(GLES30.GL_TRIANGLES, count, layer.mesh.cornerKind, from * layer.mesh.cornerSize)
    }

    /** The same part of a texture that is upside down. */
    private fun List<Float>.on(texture: GlTexture?): List<Float> =
        if (texture?.startsAtTop == true) listOf(this[0], -this[1], this[2], 1 - this[3]) else this

    private fun enable(
        what: Int,
        on: Boolean,
    ) = if (on) GLES30.glEnable(what) else GLES30.glDisable(what)

    private fun newSheet(
        width: Int,
        height: Int,
    ): Sheet {
        sheet?.delete()
        sheet = null
        return Sheet(width, height).also { sheet = it }
    }

    /** What the cards are painted on. The picture is made with smooth edges first, and has to be copied to be read. */
    private class Sheet(
        val width: Int,
        val height: Int,
    ) {
        private val buffers = mutableListOf<Int>()
        val smooth = frame(samples = 4, GLES30.GL_COLOR_ATTACHMENT0 to GLES30.GL_RGBA8, GLES30.GL_DEPTH_ATTACHMENT to GLES30.GL_DEPTH_COMPONENT24)
        private val flat = frame(samples = 0, GLES30.GL_COLOR_ATTACHMENT0 to GLES30.GL_RGBA8)

        private fun frame(
            samples: Int,
            vararg parts: Pair<Int, Int>,
        ): Int {
            val frame = glName(GLES30::glGenFramebuffers)
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, frame)
            for ((place, kind) in parts) {
                val buffer = glName(GLES30::glGenRenderbuffers).also { buffers += it }
                GLES30.glBindRenderbuffer(GLES30.GL_RENDERBUFFER, buffer)
                GLES30.glRenderbufferStorageMultisample(GLES30.GL_RENDERBUFFER, samples, kind, width, height)
                GLES30.glFramebufferRenderbuffer(GLES30.GL_FRAMEBUFFER, place, GLES30.GL_RENDERBUFFER, buffer)
            }
            val state = GLES30.glCheckFramebufferStatus(GLES30.GL_FRAMEBUFFER)
            check(state == GLES30.GL_FRAMEBUFFER_COMPLETE) { "Can't paint a card of $width by $height: $state" }
            return frame
        }

        fun read(): Bitmap {
            GLES30.glBindFramebuffer(GLES30.GL_READ_FRAMEBUFFER, smooth)
            GLES30.glBindFramebuffer(GLES30.GL_DRAW_FRAMEBUFFER, flat)
            GLES30.glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, GLES30.GL_COLOR_BUFFER_BIT, GLES30.GL_NEAREST)
            GLES30.glBindFramebuffer(GLES30.GL_READ_FRAMEBUFFER, flat)
            val pixels = ByteBuffer.allocateDirect(width * height * 4)
            GLES30.glReadPixels(0, 0, width, height, GLES30.GL_RGBA, GLES30.GL_UNSIGNED_BYTE, pixels)
            return Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888).also { it.copyPixelsFromBuffer(pixels) }
        }

        fun delete() {
            GLES30.glDeleteFramebuffers(2, intArrayOf(smooth, flat), 0)
            GLES30.glDeleteRenderbuffers(buffers.size, buffers.toIntArray(), 0)
        }
    }

    private companion object {
        /** What the three textures are called in the program. */
        val TEXTURES = listOf("first", "right", "second")

        const val AT = 0
        const val UV = 1
        const val UV2 = 2

        /** Five numbers of four bytes. */
        const val SQUARE_POINT = 20

        const val VERTEX = """#version 300 es
precision highp float;
uniform vec4 place0, place1, place2, view, firstPart, secondPart;
layout(location = 0) in vec3 at;
layout(location = 1) in vec2 uv;
layout(location = 2) in vec2 uv2;
out vec2 a, b;
out float x;
void main() {
    vec4 p = vec4(at, 1.0);
    vec3 w = vec3(dot(place0, p), dot(place1, p), dot(place2, p));
    a = uv * firstPart.xy + firstPart.zw;
    b = uv2 * secondPart.xy + secondPart.zw;
    x = w.x;
    gl_Position = vec4(w.x * view.x + view.y, w.z * view.z + view.w, -w.y * 0.5, 1.0);
}
"""

        /** What each number does is in tools/card_frames.py. */
        const val FRAGMENT = """#version 300 es
precision highp float;
uniform sampler2D first, right, second;
uniform vec4 color, secondColor;
uniform float split;
uniform bool halves;
uniform int brush;
in vec2 a, b;
in float x;
out vec4 o;
void main() {
    vec4 left = texture(first, a);
    vec4 other = texture(right, a);
    vec4 s = texture(second, b);
    vec4 t = halves && brush != 3 && a.x >= split ? other : left;
    vec3 shade = color.rgb * mix(vec3(1.0), s.rgb * secondColor.rgb * 2.0, s.a * secondColor.a);
    if (brush == 0) o = vec4(t.rgb * color.rgb, 1.0);
    else if (brush == 1) o = vec4(t.rgb, 1.0);
    else if (brush == 2) o = vec4(t.rgb * shade, 1.0);
    else if (brush == 3) o = vec4(t.rgb * (halves && x >= 0.0 ? secondColor.rgb : color.rgb), 1.0);
    else if (brush == 4) o = vec4(t.rgb + t.a * 0.8 * color.rgb, 1.0);
    else if (brush == 5) o = vec4(mix(vec3(1.0), min(t.rgb + color.rgb, 1.0), t.a), 1.0);
    else if (brush == 6) o = vec4(mix(vec3(1.0), t.rgb * color.rgb, t.a), 1.0);
    else if (brush == 8) o = vec4(t.rgb * color.rgb * color.a, 0.0);
    else if (brush == 10) o = vec4(0.0, 0.0, 0.0, 1.0 - min(dot(shade, vec3(1.0 / 3.0)), 1.0));
    else if (brush >= 11) o = vec4(1.0);
    else o = t * color;
}
"""
    }
}
