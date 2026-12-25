package io.github.ih8legal.hearthsounds.models

import android.opengl.GLES30
import io.github.ih8legal.hearthsounds.cards.checkGl
import io.github.ih8legal.hearthsounds.cards.glName
import io.github.ih8legal.hearthsounds.cards.glProgram
import java.nio.ByteBuffer

/** Paints a scene into whatever OpenGL draws to at the time. It belongs to the thread and the context that make it. */
internal class ModelPainter(
    private val scene: DiamondScene,
) {
    private val textures = scene.textures.mapValues { (_, texture) -> upload(texture) }
    private val meshes = scene.meshes.mapValues { (_, points) -> upload(points) }
    private val programs = HashMap<String, GlProgram>()
    private val things = scene.model.things.map(::PaintedThing)

    init {
        checkGl()
    }

    /** @param seconds how long it has been shown */
    fun paint(
        moment: Double,
        seconds: Double,
    ) {
        GLES30.glEnable(GLES30.GL_DEPTH_TEST)
        checkGl("27: GLES30.glEnable(GLES30.GL_DEPTH_TEST)")
        GLES30.glDepthFunc(GLES30.GL_LEQUAL)
        checkGl("28: GLES30.glDepthFunc(GLES30.GL_LEQUAL)")
        GLES30.glFrontFace(GLES30.GL_CW)
        checkGl("29: GLES30.glFrontFace(GLES30.GL_CW)")
        GLES30.glVertexAttrib4f(TINT, 1f, 1f, 1f, 1f) // for meshes without colors
        checkGl("30: GLES30.glVertexAttrib4f(TINT, 1f, 1f, 1f, 1f)")
        for (thing in things) if (thing.about.isThere(moment)) thing.paint(moment, seconds)
        // What comes next doesn't expect any of this.
        GLES30.glBindVertexArray(0)
        checkGl("33: GLES30.glBindVertexArray(0)")
        GLES30.glColorMask(true, true, true, true)
        checkGl("34: GLES30.glColorMask(true, true, true, true)")
        GLES30.glDepthMask(true)
        checkGl("35: GLES30.glDepthMask(true)")
        GLES30.glDisable(GLES30.GL_CULL_FACE)
        checkGl("36: GLES30.glDisable(GLES30.GL_CULL_FACE)")
        GLES30.glDisable(GLES30.GL_DEPTH_TEST)
        checkGl("37: GLES30.glDisable(GLES30.GL_DEPTH_TEST)")
    }

    private inner class PaintedThing(
        val about: ModelThing,
    ) {
        private val paints = ModelProgram(about.paint) { number -> scene.textures.getValue(number).source.let { it.tilesAcross to it.tilesUp } }
        private val program = programs.getOrPut(paints.fragment) { GlProgram(paints.fragment) }
        private val recording = about.recording?.let(scene.model.recordings::get)
        private val piece = scene.meshes.getValue(about.mesh).mesh.piece(about.piece)
        private val corners = scene.meshes.getValue(about.mesh).mesh.cornerSize

        fun paint(
            moment: Double,
            seconds: Double,
        ) {
            GLES30.glUseProgram(program.name)
            checkGl("53: GLES30.glUseProgram(program.name)")
            val place = about.place(moment, seconds)
            for (row in 0 until 3) program.set("place$row", place.copyOfRange(row * 4, row * 4 + 4))
            val (middle, height, size) = scene.model.view
            program.set("view", floatArrayOf(2 / size, -2 * middle / size, 2 / size, -2 * height / size))
            checkGl("57: program.set('view', floatArrayOf(2 / size, -2 * middle / size, 2 / size, -2 * height / size))")
            for ((name, numbers) in paints.numbers(moment, seconds)) { program.set(name, numbers); checkGl("numbers for $name: ${numbers.size}") }
            var unit = 0
            for ((name, number) in paints.textures) { program.texture(name, unit++, textures.getValue(number)); checkGl("texture for $name") }
            // The program always has this texture, so it needs one, even if it doesn't look there.
            program.texture("recording", unit, recording?.let { textures.getValue(it.texture) } ?: 0)
            checkGl("62: program.texture('recording', unit, recording?.let { textures.getValue(it.texture) } ?: 0)")
            val tape = program.place("tape")
            if (recording == null) {
                GLES30.glUniform4i(tape, 0, 1, 1, 1)
                checkGl("65: GLES30.glUniform4i(tape, 0, 1, 1, 1)")
            } else {
                val source = scene.textures.getValue(recording.texture).source
                val rows = (recording.points * recording.frames + source.width - 1) / source.width
                GLES30.glUniform4i(tape, recording.points, source.width, source.height, rows + 1)
                checkGl("69: GLES30.glUniform4i(tape, recording.points, source.width, source.height, rows + 1)")
                val (frame, next, between) = recording.at(moment)
                GLES30.glUniform2i(program.place("frames"), frame, next)
                checkGl("71: GLES30.glUniform2i(program.place('frames'), frame, next)")
                program.set("between", floatArrayOf(between))
                checkGl("72: program.set('between', floatArrayOf(between))")
            }

            val shows = !about.paint.cuts
            GLES30.glColorMask(shows, shows, shows, shows)
            checkGl("76: GLES30.glColorMask(shows, shows, shows, shows)")
            GLES30.glDepthMask(!about.flat)
            checkGl("77: GLES30.glDepthMask(!about.flat)")
            if (about.blend == null) {
                GLES30.glDisable(GLES30.GL_BLEND)
                checkGl("79: GLES30.glDisable(GLES30.GL_BLEND)")
            } else {
                GLES30.glEnable(GLES30.GL_BLEND)
                checkGl("81: GLES30.glEnable(GLES30.GL_BLEND)")
                val (source, target, sourceAlpha, targetAlpha) = about.blend.map(BLENDING::get)
                GLES30.glBlendFuncSeparate(source, target, sourceAlpha, targetAlpha)
                checkGl("83: GLES30.glBlendFuncSeparate(source, target, sourceAlpha, targetAlpha)")
            }
            if (about.cull == ModelThing.BACK || about.cull == ModelThing.FRONT) {
                GLES30.glEnable(GLES30.GL_CULL_FACE)
                checkGl("86: GLES30.glEnable(GLES30.GL_CULL_FACE)")
                GLES30.glCullFace(if (about.cull == ModelThing.FRONT) GLES30.GL_FRONT else GLES30.GL_BACK)
                checkGl("87: GLES30.glCullFace(if (about.cull == ModelThing.FRONT) GLES30.GL_FRONT else GLES30.GL_BACK)")
            } else {
                GLES30.glDisable(GLES30.GL_CULL_FACE)
                checkGl("89: GLES30.glDisable(GLES30.GL_CULL_FACE)")
            }
            GLES30.glBindVertexArray(meshes.getValue(about.mesh))
            checkGl("91: GLES30.glBindVertexArray(meshes.getValue(about.mesh))")
            val kind = if (corners == 4) GLES30.GL_UNSIGNED_INT else GLES30.GL_UNSIGNED_SHORT
            GLES30.glDrawElements(GLES30.GL_TRIANGLES, piece[1], kind, piece[0] * corners)
            checkGl("93: GLES30.glDrawElements(GLES30.GL_TRIANGLES, piece[1], kind, piece[0] * corners)")
        }
    }

    private fun upload(texture: ModelTexture): Int {
        fun edge(tiles: Boolean) = if (tiles) GLES30.GL_REPEAT else GLES30.GL_CLAMP_TO_EDGE
        val name = glName(GLES30::glGenTextures)
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, name)
        checkGl("100: GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, name)")
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, edge(texture.source.tilesAcross))
        checkGl("101: GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_S, edge(texture.source.tilesAcross))")
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, edge(texture.source.tilesUp))
        checkGl("102: GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_WRAP_T, edge(texture.source.tilesUp))")
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_LINEAR_MIPMAP_LINEAR)
        checkGl("103: GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MIN_FILTER, GLES30.GL_LINEAR_MIPMAP_LINEAR)")
        GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR)
        checkGl("104: GLES30.glTexParameteri(GLES30.GL_TEXTURE_2D, GLES30.GL_TEXTURE_MAG_FILTER, GLES30.GL_LINEAR)")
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
        checkGl("116: GLES30.glGenerateMipmap(GLES30.GL_TEXTURE_2D)")
        return name
    }

    private fun upload(points: ModelPoints): Int {
        val name = glName(GLES30::glGenVertexArrays)
        GLES30.glBindVertexArray(name)
        checkGl("122: GLES30.glBindVertexArray(name)")
        fill(GLES30.GL_ARRAY_BUFFER, points.points)
        fill(GLES30.GL_ELEMENT_ARRAY_BUFFER, points.corners)
        val mesh = points.mesh
        numbers(AT, 3, mesh.at)
        numbers(UV, 2, mesh.uv)
        numbers(UV2, 2, mesh.uv2)
        numbers(TINT, 4, mesh.tint)
        numbers(NUMBER, 1, mesh.number)
        GLES30.glBindVertexArray(0)
        checkGl("131: GLES30.glBindVertexArray(0)")
        return name
    }

    private fun fill(
        kind: Int,
        bytes: ByteBuffer,
    ) {
        GLES30.glBindBuffer(kind, glName(GLES30::glGenBuffers))
        checkGl("139: GLES30.glBindBuffer(kind, glName(GLES30::glGenBuffers))")
        GLES30.glBufferData(kind, bytes.remaining(), bytes.duplicate(), GLES30.GL_STATIC_DRAW)
        checkGl("140: GLES30.glBufferData(kind, bytes.remaining(), bytes.duplicate(), GLES30.GL_STATIC_DRAW)")
    }

    private fun numbers(
        place: Int,
        count: Int,
        about: List<Int>?,
    ) {
        val (start, size, next) = about ?: return
        GLES30.glEnableVertexAttribArray(place)
        checkGl("149: GLES30.glEnableVertexAttribArray(place)")
        when (size) {
            4 -> GLES30.glVertexAttribPointer(place, count, GLES30.GL_FLOAT, false, next, start)
            2 -> GLES30.glVertexAttribPointer(place, count, GLES30.GL_HALF_FLOAT, false, next, start)
            else -> GLES30.glVertexAttribPointer(place, count, GLES30.GL_UNSIGNED_BYTE, true, next, start)
        }
    }

    private companion object {
        // Like in ModelProgram.VERTEX.
        const val AT = 0
        const val UV = 1
        const val UV2 = 2
        const val TINT = 3
        const val NUMBER = 4

        /** By Unity's numbers for them. */
        val BLENDING =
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
private class GlProgram(
    fragment: String,
) {
    val name = glProgram(ModelProgram.VERTEX, fragment)

    /** By its name: where a number is, and what kind it has. */
    private val numbers: Map<String, Pair<Int, Int>>

    init {
        val count = IntArray(1)
        GLES30.glGetProgramiv(name, GLES30.GL_ACTIVE_UNIFORMS, count, 0)
        checkGl("194: GLES30.glGetProgramiv(name, GLES30.GL_ACTIVE_UNIFORMS, count, 0)")
        numbers =
            (0 until count[0]).associate { i ->
                val size = IntArray(1); val kind = IntArray(1)
                val own = GLES30.glGetActiveUniform(name, i, size, 0, kind, 0).removeSuffix("[0]")
                own to (GLES30.glGetUniformLocation(name, own) to kind[0])
            }
    }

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
        checkGl("225: GLES30.glActiveTexture(GLES30.GL_TEXTURE0 + unit)")
        GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, texture)
        checkGl("226: GLES30.glBindTexture(GLES30.GL_TEXTURE_2D, texture)")
        GLES30.glUniform1i(place(what), unit)
        checkGl("227: GLES30.glUniform1i(place(what), unit)")
    }
}
