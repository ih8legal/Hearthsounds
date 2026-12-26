package io.github.ih8legal.hearthsounds.models

import android.opengl.GLES30
import io.github.ih8legal.hearthsounds.cards.LoadedPixels
import io.github.ih8legal.hearthsounds.cards.glName
import io.github.ih8legal.hearthsounds.cards.glProgram
import java.nio.ByteBuffer

/**
 * What OpenGL keeps of a scene's textures and meshes, and the programs that paint with them. It belongs to the thread and
 * the context that make it.
 */
internal class GlThings(
    private val textures: Map<Int, LoadedPixels>,
    private val meshes: Map<Int, ModelPoints>,
) {
    private val pictures = textures.mapValues { (_, texture) -> upload(texture) }
    private val points = meshes.mapValues { (_, mesh) -> upload(mesh) }
    private val programs = HashMap<Pair<String, Boolean>, GlProgram>()

    fun source(texture: Int) = textures.getValue(texture).source

    fun mesh(number: Int): ModelMesh = meshes.getValue(number).mesh

    /** What paints a thing. */
    fun paints(paint: ModelPaint) = ModelProgram(paint) { number -> source(number).let { it.tilesAcross to it.tilesUp } }

    fun program(
        paints: ModelProgram,
        hasBones: Boolean = false,
    ): GlProgram =
        programs.getOrPut(paints.fragment to hasBones) {
            GlProgram(if (hasBones) ModelProgram.VERTEX_WITH_BONES else ModelProgram.VERTEX, paints.fragment)
        }

    /**
     * Gives a program the textures and numbers that its paint has at a moment.
     *
     * @param seconds how long the scene has been shown
     * @param recording the texture with where the points of the mesh are, if they were recorded
     */
    fun fill(
        program: GlProgram,
        paints: ModelProgram,
        moment: Double,
        seconds: Double,
        recording: Int? = null,
    ) {
        for ((name, numbers) in paints.numbers(moment, seconds)) program.set(name, numbers)
        var unit = 0
        for ((name, number) in paints.textures) program.texture(name, unit++, pictures.getValue(number))
        // The program always has this texture, so it needs one, even if it doesn't look there.
        program.texture("recording", unit, recording?.let(pictures::getValue) ?: 0)
        if (recording == null) GLES30.glUniform4i(program.place("tape"), 0, 1, 1, 1)
    }

    fun draw(
        mesh: Int,
        about: ModelMesh,
        piece: Int,
    ) {
        val (first, count) = about.piece(piece)
        GLES30.glBindVertexArray(points.getValue(mesh))
        val kind = if (about.cornerSize == 4) GLES30.GL_UNSIGNED_INT else GLES30.GL_UNSIGNED_SHORT
        GLES30.glDrawElements(GLES30.GL_TRIANGLES, count, kind, first * about.cornerSize)
    }

    /** Comes before the first thing of a picture. */
    fun begin() {
        GLES30.glEnable(GLES30.GL_DEPTH_TEST)
        GLES30.glDepthFunc(GLES30.GL_LEQUAL)
        GLES30.glFrontFace(GLES30.GL_CW)
        GLES30.glVertexAttrib4f(TINT, 1f, 1f, 1f, 1f) // for meshes without colors
        GLES30.glVertexAttrib4f(NORMAL, 0f, 1f, 0f, 0f) // for those that don't say which way they face
        GLES30.glVertexAttrib4f(WEIGHTS, 1f, 0f, 0f, 0f) // and for those where each point has only one bone
    }

    /** What comes next doesn't expect any of this. */
    fun end() {
        GLES30.glBindVertexArray(0)
        GLES30.glColorMask(true, true, true, true)
        GLES30.glDepthMask(true)
        GLES30.glDisable(GLES30.GL_CULL_FACE)
        GLES30.glDisable(GLES30.GL_DEPTH_TEST)
    }

    /**
     * Says how the next thing goes over what is there.
     *
     * @param blend with Unity's numbers, or null if it covers everything
     * @param cull which side can't be seen, with Unity's numbers
     * @param shows whether it is painted at all, or only keeps others from being painted behind it
     * @param isFlat it can't hide what is painted later
     */
    fun mix(
        blend: List<Int>?,
        cull: Int,
        shows: Boolean,
        isFlat: Boolean,
    ) {
        GLES30.glColorMask(shows, shows, shows, shows)
        GLES30.glDepthMask(!isFlat)
        if (blend == null) {
            GLES30.glDisable(GLES30.GL_BLEND)
        } else {
            GLES30.glEnable(GLES30.GL_BLEND)
            val (source, target, sourceAlpha, targetAlpha) = blend.map(BLENDING::get)
            GLES30.glBlendFuncSeparate(source, target, sourceAlpha, targetAlpha)
        }
        if (cull == ModelThing.BACK || cull == ModelThing.FRONT) {
            GLES30.glEnable(GLES30.GL_CULL_FACE)
            GLES30.glCullFace(if (cull == ModelThing.FRONT) GLES30.GL_FRONT else GLES30.GL_BACK)
        } else {
            GLES30.glDisable(GLES30.GL_CULL_FACE)
        }
    }

    private fun upload(texture: LoadedPixels): Int {
        fun edge(tiles: Boolean) = if (tiles) GLES30.GL_REPEAT else GLES30.GL_CLAMP_TO_EDGE
        val name = glName(GLES30::glGenTextures)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, name)
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, edge(texture.source.tilesAcross))
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, edge(texture.source.tilesUp))
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_LINEAR_MIPMAP_LINEAR)
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR)
        GLES30.glTexImage2D(
            GLES30.GL_TEXTURE_2D,
            0,
            GLES30.GL_RGBA8,
            texture.source.width,
            texture.source.height,
            0,
            GLES30.GL_RGBA,
            GLES30.GL_UNSIGNED_BYTE,
            texture.pixels.duplicate(), // Another one of these can be reading it too.
        )
        GLES30.glGenerateMipmap(GLES30.GL_TEXTURE_2D)
        return name
    }

    private fun upload(points: ModelPoints): Int {
        val name = glName(GLES30::glGenVertexArrays)
        GLES30.glBindVertexArray(name)
        fill(GLES30.GL_ARRAY_BUFFER, points.points)
        fill(GLES30.GL_ELEMENT_ARRAY_BUFFER, points.corners)
        val mesh = points.mesh
        numbers(AT, 3, mesh.at)
        numbers(UV, 2, mesh.uv)
        numbers(UV2, 2, mesh.uv2)
        numbers(TINT, 4, mesh.tint)
        numbers(NUMBER, 1, mesh.number)
        numbers(NORMAL, 3, mesh.normal)
        numbers(WEIGHTS, mesh.weights?.last() ?: 0, mesh.weights)
        mesh.holders?.let { (start, size, next, count) ->
            GLES30.glEnableVertexAttribArray(HOLDERS)
            GLES30.glVertexAttribPointer(HOLDERS, count, WHOLE.getValue(size), false, next, start)
        }
        GLES30.glBindVertexArray(0)
        return name
    }

    private fun fill(
        kind: Int,
        bytes: ByteBuffer,
    ) {
        GLES30.glBindBuffer(kind, glName(GLES30::glGenBuffers))
        GLES30.glBufferData(kind, bytes.remaining(), bytes.duplicate(), GLES30.GL_STATIC_DRAW)
    }

    private fun numbers(
        place: Int,
        count: Int,
        about: List<Int>?,
    ) {
        val (start, size, next) = about ?: return
        GLES30.glEnableVertexAttribArray(place)
        when (size) {
            4 -> GLES30.glVertexAttribPointer(place, count, GLES30.GL_FLOAT, false, next, start)
            2 -> GLES30.glVertexAttribPointer(place, count, GLES30.GL_HALF_FLOAT, false, next, start)
            else -> GLES30.glVertexAttribPointer(place, count, GLES30.GL_UNSIGNED_BYTE, true, next, start)
        }
    }

    companion object {
        // Like in ModelProgram.VERTEX.
        const val AT = 0
        const val UV = 1
        private const val UV2 = 2
        const val TINT = 3
        private const val NUMBER = 4
        const val NORMAL = 5
        private const val WEIGHTS = 6
        private const val HOLDERS = 7

        /** The kinds of whole numbers, by how many bytes they have. */
        private val WHOLE = mapOf(1 to GLES30.GL_UNSIGNED_BYTE, 2 to GLES30.GL_UNSIGNED_SHORT, 4 to GLES30.GL_UNSIGNED_INT)

        /** By Unity's numbers for them. */
        private val BLENDING =
            listOf(
                GLES30.GL_ZERO,
                GLES30.GL_ONE,
                GLES30.GL_DST_COLOR,
                GLES30.GL_SRC_COLOR,
                GLES30.GL_ONE_MINUS_DST_COLOR,
                GLES30.GL_SRC_ALPHA,
                GLES30.GL_ONE_MINUS_SRC_COLOR,
                GLES30.GL_DST_ALPHA,
                GLES30.GL_ONE_MINUS_DST_ALPHA,
                GLES30.GL_SRC_ALPHA_SATURATE,
                GLES30.GL_ONE_MINUS_SRC_ALPHA,
            )
    }
}

/** A program with the places of its numbers. */
internal class GlProgram(
    vertex: String,
    fragment: String,
) {
    private val name = glProgram(vertex, fragment)

    /** By its name: where a number is, and what kind it has. */
    private val numbers: Map<String, Pair<Int, Int>>

    init {
        val count = IntArray(1)
        GLES30.glGetProgramiv(name, GLES30.GL_ACTIVE_UNIFORMS, count, 0)
        numbers =
            (0 until count[0]).associate { i ->
                val size = IntArray(1)
                val kind = IntArray(1) // Android can't put both into one array.
                val own = GLES30.glGetActiveUniform(name, i, size, 0, kind, 0).removeSuffix("[0]")
                own to (GLES30.glGetUniformLocation(name, own) to kind[0])
            }
    }

    fun use() = GLES30.glUseProgram(name)

    /** OpenGL doesn't mind numbers for a place that isn't there. */
    fun place(what: String): Int = numbers[what]?.first ?: -1

    /** The program doesn't have to use all numbers that there are. */
    fun set(
        what: String,
        values: FloatArray,
    ) {
        val (place, kind) = numbers[what] ?: return
        when (kind) {
            GLES30.GL_FLOAT_VEC4 -> GLES30.glUniform4fv(place, values.size / 4, values, 0)
            GLES30.GL_FLOAT_VEC3 -> GLES30.glUniform3fv(place, values.size / 3, values, 0)
            GLES30.GL_FLOAT_VEC2 -> GLES30.glUniform2fv(place, values.size / 2, values, 0)
            else -> GLES30.glUniform1fv(place, values.size, values, 0)
        }
    }

    fun texture(
        what: String,
        unit: Int,
        texture: Int,
    ) {
        GLES30.glActiveTexture(GLES30.GL_TEXTURE0 + unit)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, texture)
        GLES30.glUniform1i(place(what), unit)
    }
}
