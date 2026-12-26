package io.github.ih8legal.hearthsounds.cards

import android.opengl.EGL14
import android.opengl.EGLConfig
import android.opengl.EGLExt
import android.opengl.GLES30
import android.view.Surface
import java.nio.Buffer
import java.nio.ByteBuffer
import java.nio.ByteOrder

/**
 * OpenGL for the thread that makes it.
 *
 * @param window where to show what is drawn, or null if it isn't for the screen
 * @param isDeep if things are drawn right there that can be behind each other. Their edges are smooth where the phone can
 * do that.
 */
internal class GlContext(
    private val window: Surface? = null,
    private val isDeep: Boolean = false,
) {
    private val display = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY)
    private var context = EGL14.EGL_NO_CONTEXT
    private var surface = EGL14.EGL_NO_SURFACE

    init {
        try {
            start()
        } catch (e: IllegalStateException) {
            close()
            throw e
        }
    }

    private fun start() {
        val numbers = IntArray(2)
        checkEgl(EGL14.eglInitialize(display, numbers, 0, numbers, 1))
        val config = (if (isDeep) choose(SMOOTH) else null) ?: checkNotNull(choose(0)) { "OpenGL has no format for this" }
        val version = intArrayOf(EGL14.EGL_CONTEXT_CLIENT_VERSION, 3, EGL14.EGL_NONE)
        context = EGL14.eglCreateContext(display, config, EGL14.EGL_NO_CONTEXT, version, 0)
        checkEgl(context != EGL14.EGL_NO_CONTEXT)
        // Cards are drawn into buffers of their own. If they aren't shown, this one is only here because there has to be one.
        val tiny = intArrayOf(EGL14.EGL_WIDTH, 1, EGL14.EGL_HEIGHT, 1, EGL14.EGL_NONE)
        surface =
            if (window == null) {
                EGL14.eglCreatePbufferSurface(display, config, tiny, 0)
            } else {
                EGL14.eglCreateWindowSurface(display, config, window, intArrayOf(EGL14.EGL_NONE), 0)
            }
        checkEgl(surface != EGL14.EGL_NO_SURFACE)
        use()
    }

    /** @param samples how many times each pixel is drawn */
    private fun choose(samples: Int): EGLConfig? {
        val wanted =
            intArrayOf(
                EGL14.EGL_RENDERABLE_TYPE,
                EGLExt.EGL_OPENGL_ES3_BIT_KHR,
                EGL14.EGL_SURFACE_TYPE,
                if (window == null) EGL14.EGL_PBUFFER_BIT else EGL14.EGL_WINDOW_BIT,
                EGL14.EGL_RED_SIZE,
                8,
                EGL14.EGL_GREEN_SIZE,
                8,
                EGL14.EGL_BLUE_SIZE,
                8,
                EGL14.EGL_ALPHA_SIZE,
                8,
                EGL14.EGL_DEPTH_SIZE,
                if (isDeep) DEEP else 0,
                EGL14.EGL_SAMPLES,
                samples,
                EGL14.EGL_NONE,
            )
        val found = arrayOfNulls<EGLConfig>(1)
        val count = IntArray(1)
        checkEgl(EGL14.eglChooseConfig(display, wanted, 0, found, 0, 1, count, 0))
        return found[0].takeIf { count[0] > 0 }
    }

    /** Makes everything that comes next go here, and not to another one of this thread. */
    fun use() = checkEgl(EGL14.eglMakeCurrent(display, surface, surface, context))

    /** Shows what was drawn. This fails if the window is gone, or if Android has taken away what is on the graphics chip. */
    fun show() = checkEgl(EGL14.eglSwapBuffers(display, surface))

    /** Lets go of it, and of everything that was made with it. */
    fun close() {
        EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT)
        if (surface != EGL14.EGL_NO_SURFACE) EGL14.eglDestroySurface(display, surface)
        if (context != EGL14.EGL_NO_CONTEXT) EGL14.eglDestroyContext(display, context)
    }

    private companion object {
        const val SMOOTH = 4
        const val DEEP = 24
    }
}

private fun checkEgl(worked: Boolean) = check(worked) { "OpenGL isn't available: ${EGL14.eglGetError()}" }

internal fun checkGl() {
    val error = GLES30.glGetError()
    check(error == GLES30.GL_NO_ERROR) { "OpenGL error $error" }
}

/** Builds a program from its two parts. */
internal fun glProgram(
    vertex: String,
    fragment: String,
): Int {
    val program = GLES30.glCreateProgram()
    val state = IntArray(1)
    for ((kind, source) in listOf(GLES30.GL_VERTEX_SHADER to vertex, GLES30.GL_FRAGMENT_SHADER to fragment)) {
        val shader = GLES30.glCreateShader(kind)
        GLES30.glShaderSource(shader, source)
        GLES30.glCompileShader(shader)
        GLES30.glGetShaderiv(shader, GLES30.GL_COMPILE_STATUS, state, 0)
        check(state[0] != 0) { "A program for OpenGL doesn't compile: ${GLES30.glGetShaderInfoLog(shader)}" }
        GLES30.glAttachShader(program, shader)
        GLES30.glDeleteShader(shader) // It stays as long as the program needs it.
    }
    GLES30.glLinkProgram(program)
    GLES30.glGetProgramiv(program, GLES30.GL_LINK_STATUS, state, 0)
    check(state[0] != 0) { "A program for OpenGL doesn't link: ${GLES30.glGetProgramInfoLog(program)}" }
    return program
}

/** One number from the functions that make names for new things. */
internal inline fun glName(make: (Int, IntArray, Int) -> Unit): Int = IntArray(1).also { make(1, it, 0) }[0]

/** A copy that code outside of Java can read. */
internal fun directBuffer(
    bytes: ByteArray,
    start: Int = 0,
    size: Int = bytes.size,
): ByteBuffer {
    val buffer = ByteBuffer.allocateDirect(size).order(ByteOrder.nativeOrder()).put(bytes, start, size)
    (buffer as Buffer).rewind() // ByteBuffer has its own rewind() only on newer phones.
    return buffer
}
