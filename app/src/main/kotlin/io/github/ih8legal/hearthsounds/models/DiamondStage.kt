package io.github.ih8legal.hearthsounds.models

import android.graphics.Bitmap
import android.opengl.GLES30
import android.opengl.GLUtils
import android.view.Surface
import io.github.ih8legal.hearthsounds.cards.GlContext
import io.github.ih8legal.hearthsounds.cards.checkGl
import io.github.ih8legal.hearthsounds.cards.glName
import io.github.ih8legal.hearthsounds.cards.glProgram
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.roundToInt

/**
 * Draws a diamond card on a part of the screen: what is behind the scene, a picture of the scene as it is at the
 * moment, and what covers it. It belongs to the thread that makes it.
 */
internal class DiamondStage(
    window: Surface,
    private val scene: DiamondScene,
) {
    private val gl = GlContext(window)
    private val painter: ModelPainter
    private val program: Int
    private val behind: Int
    private val front: Int
    private val card: Triangles
    private val opening: Triangles
    private var sheet: Sheet? = null

    init {
        try {
            painter = ModelPainter(scene)
            program = glProgram(VERTEX, FRAGMENT)
            behind = upload(scene.frame.behind)
            front = upload(scene.frame.front)
            // Pictures from Android start with their upper row.
            card = Triangles(floatArrayOf(0f, 0f, 0f, 1f, 1f, 0f, 1f, 1f, 0f, 1f, 0f, 0f, 0f, 1f, 0f, 0f, 1f, 0f, 1f, 1f, 1f, 1f, 1f, 0f))
            opening = Triangles(scene.frame.window)
            checkGl()
        } catch (e: IllegalStateException) {
            gl.close()
            throw e
        }
    }

    /**
     * Shows a moment.
     *
     * @param width of the window, in pixels
     * @param seconds how long the card has been shown
     * @return false if the window is gone
     */
    fun draw(
        width: Int,
        height: Int,
        moment: Double,
        seconds: Double,
    ): Boolean {
        val side = (width * opening.scale).roundToInt().coerceIn(SMALLEST, LARGEST)
        val sheet = sheet?.takeIf { it.side == side } ?: newSheet(side)
        sheet.begin()
        painter.paint(moment, seconds)
        sheet.finish()

        GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, 0)
        checkGl("67: GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, 0)")
        GLES30.glViewport(0, 0, width, height)
        checkGl("68: GLES30.glViewport(0, 0, width, height)")
        GLES30.glClearColor(0f, 0f, 0f, 0f)
        checkGl("69: GLES30.glClearColor(0f, 0f, 0f, 0f)")
        GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT)
        checkGl("70: GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT)")
        GLES30.glEnable(GLES30.GL_BLEND)
        checkGl("71: GLES30.glEnable(GLES30.GL_BLEND)")
        GLES30.glBlendFunc(GLES30.GL_ONE, GLES30.GL_ONE_MINUS_SRC_ALPHA)
        checkGl("72: GLES30.glBlendFunc(GLES30.GL_ONE, GLES30.GL_ONE_MINUS_SRC_ALPHA)")
        GLES30.glUseProgram(program)
        checkGl("73: GLES30.glUseProgram(program)")
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0)
        checkGl("74: GLES30.glActiveTexture(GLES30.GL_TEXTURE0)")
        for ((triangles, picture) in listOf(card to behind, opening to sheet.picture, card to front)) {
            GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, picture)
            checkGl("76: GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, picture)")
            triangles.draw()
        }
        checkGl()
        return gl.show()
    }

    private fun newSheet(side: Int): Sheet {
        sheet?.delete()
        sheet = null
        return Sheet(side).also { sheet = it }
    }

    fun close() = gl.close()

    private fun upload(picture: Bitmap): Int {
        val name = newTexture(GLES30.GL_LINEAR_MIPMAP_LINEAR)
        GLUtils.texImage2D(GLES30.GL_TEXTURE_2D, 0, picture, 0)
        GLES30.glGenerateMipmap(GLES30.GL_TEXTURE_2D)
        checkGl("94: GLES30.glGenerateMipmap(GLES30.GL_TEXTURE_2D)")
        return name
    }

    private fun newTexture(whenSmaller: Int): Int {
        val name = glName(GLES30::glGenTextures)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, name)
        checkGl("100: GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, name)")
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, GLES30.GL_CLAMP_TO_EDGE)
        checkGl("101: GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, GLES30.GL_CLAMP_TO_EDGE)")
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, GLES30.GL_CLAMP_TO_EDGE)
        checkGl("102: GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, GLES30.GL_CLAMP_TO_EDGE)")
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, whenSmaller)
        checkGl("103: GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, whenSmaller)")
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR)
        checkGl("104: GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR)")
        return name
    }

    /** @param corners for each its place on the card and on the picture, both to the right and up */
    private class Triangles(
        corners: FloatArray,
    ) {
        private val name = glName(GLES30::glGenVertexArrays)
        private val count = corners.size / CORNER

        /** How large the picture is, compared with the card's width. */
        val scale: Float

        init {
            val rows = corners.toList().chunked(CORNER)
            val left = rows.minBy { it[2] }
            val right = rows.maxBy { it[2] }
            scale = (right[0] - left[0]) / (right[2] - left[2])
            val bytes = ByteBuffer.allocateDirect(corners.size * 4).order(ByteOrder.nativeOrder())
            bytes.asFloatBuffer().put(corners)
            GLES30.glBindVertexArray(name)
            checkGl("125: GLES30.glBindVertexArray(name)")
            GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, glName(GLES30::glGenBuffers))
            checkGl("126: GLES30.glBindBuffer(GLES30.GL_ARRAY_BUFFER, glName(GLES30::glGenBuffers))")
            GLES30.glBufferData(GLES30.GL_ARRAY_BUFFER, bytes.capacity(), bytes, GLES30.GL_STATIC_DRAW)
            checkGl("127: GLES30.glBufferData(GLES30.GL_ARRAY_BUFFER, bytes.capacity(), bytes, GLES30.GL_STATIC_DRAW)")
            for (place in 0..1) {
                GLES30.glEnableVertexAttribArray(place)
                checkGl("129: GLES30.glEnableVertexAttribArray(place)")
                GLES30.glVertexAttribPointer(place, 2, GLES30.GL_FLOAT, false, CORNER * 4, place * 8)
                checkGl("130: GLES30.glVertexAttribPointer(place, 2, GLES30.GL_FLOAT, false, CORNER * 4, place * 8)")
            }
            GLES30.glBindVertexArray(0)
            checkGl("132: GLES30.glBindVertexArray(0)")
        }

        fun draw() {
            GLES30.glBindVertexArray(name)
            checkGl("136: GLES30.glBindVertexArray(name)")
            GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, count)
            checkGl("137: GLES30.glDrawArrays(GLES30.GL_TRIANGLES, 0, count)")
            GLES30.glBindVertexArray(0)
            checkGl("138: GLES30.glBindVertexArray(0)")
        }
    }

    /** What the scene is painted on. It has smooth edges, and has to be copied before it can be used. */
    private inner class Sheet(
        val side: Int,
    ) {
        private val buffers = IntArray(2).also { GLES30.glGenRenderbuffers(2, it, 0) }
        private val frames = IntArray(2).also { GLES30.glGenFramebuffers(2, it, 0) }
        val picture = newTexture(GLES30.GL_LINEAR)

        init {
            GLES30.glTexStorage2D(GLES30.GL_TEXTURE_2D, 1, GLES30.GL_RGBA8, side, side)
            checkGl("151: GLES30.glTexStorage2D(GLES30.GL_TEXTURE_2D, 1, GLES30.GL_RGBA8, side, side)")
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, frames[0])
            checkGl("152: GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, frames[0])")
            buffer(0, GLES30.GL_COLOR_ATTACHMENT0, GLES30.GL_RGBA8)
            buffer(1, GLES30.GL_DEPTH_ATTACHMENT, GLES30.GL_DEPTH_COMPONENT24)
            checkFrame()
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, frames[1])
            checkGl("156: GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, frames[1])")
            GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0, GLES30.GL_TEXTURE_2D, picture, 0)
            checkGl("157: GLES30.glFramebufferTexture2D(GLES30.GL_FRAMEBUFFER, GLES30.GL_COLOR_ATTACHMENT0, GLES30.GL_TEXTURE_2D, picture, 0)")
            checkFrame()
        }

        private fun buffer(
            number: Int,
            place: Int,
            kind: Int,
        ) {
            GLES30.glBindRenderbuffer(GLES30.GL_RENDERBUFFER, buffers[number])
            checkGl("166: GLES30.glBindRenderbuffer(GLES30.GL_RENDERBUFFER, buffers[number])")
            GLES30.glRenderbufferStorageMultisample(GLES30.GL_RENDERBUFFER, SAMPLES, kind, side, side)
            checkGl("167: GLES30.glRenderbufferStorageMultisample(GLES30.GL_RENDERBUFFER, SAMPLES, kind, side, side)")
            GLES30.glFramebufferRenderbuffer(GLES30.GL_FRAMEBUFFER, place, GLES30.GL_RENDERBUFFER, buffers[number])
            checkGl("168: GLES30.glFramebufferRenderbuffer(GLES30.GL_FRAMEBUFFER, place, GLES30.GL_RENDERBUFFER, buffers[number])")
        }

        private fun checkFrame() {
            val state = GLES30.glCheckFramebufferStatus(GLES30.GL_FRAMEBUFFER)
            check(state == GLES30.GL_FRAMEBUFFER_COMPLETE) { "Can't paint a scene of $side by $side: $state" }
        }

        fun begin() {
            GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, frames[0])
            checkGl("177: GLES30.glBindFramebuffer(GLES30.GL_FRAMEBUFFER, frames[0])")
            GLES30.glViewport(0, 0, side, side)
            checkGl("178: GLES30.glViewport(0, 0, side, side)")
            GLES30.glClearColor(0f, 0f, 0f, 0f)
            checkGl("179: GLES30.glClearColor(0f, 0f, 0f, 0f)")
            GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT or GLES30.GL_DEPTH_BUFFER_BIT)
            checkGl("180: GLES30.glClear(GLES30.GL_COLOR_BUFFER_BIT or GLES30.GL_DEPTH_BUFFER_BIT)")
        }

        fun finish() {
            GLES30.glBindFramebuffer(GLES30.GL_DRAW_FRAMEBUFFER, frames[1])
            checkGl("184: GLES30.glBindFramebuffer(GLES30.GL_DRAW_FRAMEBUFFER, frames[1])")
            GLES30.glBlitFramebuffer(0, 0, side, side, 0, 0, side, side, GLES30.GL_COLOR_BUFFER_BIT, GLES30.GL_NEAREST)
            checkGl("185: GLES30.glBlitFramebuffer(0, 0, side, side, 0, 0, side, side, GLES30.GL_COLOR_BUFFER_BIT, GLES30.GL_NEAREST)")
            // Nobody needs these any longer, so they don't have to be kept.
            GLES30.glInvalidateFramebuffer(GLES30.GL_READ_FRAMEBUFFER, 2, intArrayOf(GLES30.GL_COLOR_ATTACHMENT0, GLES30.GL_DEPTH_ATTACHMENT), 0)
            checkGl("187: GLES30.glInvalidateFramebuffer(GLES30.GL_READ_FRAMEBUFFER, 2, intArrayOf(GLES30.GL_COLOR_ATTACHMENT0, GLES30.GL_DEPTH_ATTACHMENT), 0)")
        }

        fun delete() {
            GLES30.glDeleteFramebuffers(2, frames, 0)
            checkGl("191: GLES30.glDeleteFramebuffers(2, frames, 0)")
            GLES30.glDeleteRenderbuffers(2, buffers, 0)
            checkGl("192: GLES30.glDeleteRenderbuffers(2, buffers, 0)")
            GLES30.glDeleteTextures(1, intArrayOf(picture), 0)
            checkGl("193: GLES30.glDeleteTextures(1, intArrayOf(picture), 0)")
        }
    }

    private companion object {
        const val SAMPLES = 4
        const val SMALLEST = 64
        const val LARGEST = 1536

        /** Two numbers for the place on the card and two for the one on the picture. */
        const val CORNER = 4

        const val VERTEX = """#version 300 es
layout(location = 0) in vec2 at;
layout(location = 1) in vec2 uv;
out vec2 a;
void main() {
    a = uv;
    gl_Position = vec4(at * 2.0 - 1.0, 0.0, 1.0);
}
"""

        const val FRAGMENT = """#version 300 es
precision highp float;
uniform sampler2D picture;
in vec2 a;
out vec4 o;
void main() {
    o = texture(picture, a);
}
"""
    }
}
