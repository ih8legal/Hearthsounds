package io.github.ih8legal.hearthsounds.models

import io.github.ih8legal.hearthsounds.art.Affine
import io.github.ih8legal.hearthsounds.art.LookShader
import kotlin.math.PI

/**
 * The OpenGL program that paints one thing in a scene, and the numbers it needs for each moment. The program is put
 * together from the steps that the thing's [ModelPaint] has. They do the same as about thirty of the game's programs,
 * see tools/model_paints.py.
 *
 * @param tiles whether a texture goes on past its edges, to the right and up, by its number
 */
class ModelProgram(
    private val paint: ModelPaint,
    private val tiles: (Int) -> Pair<Boolean, Boolean>,
) {
    private val look = paint.look?.let { LookShader(it, forModel = true, isSolid = paint.solid) }
    private val steps = if (look == null) paint.steps else emptyMap()

    /** The names of the textures in the program. */
    val textures: Map<String, Int> =
        look?.textures ?: buildMap {
            for ((name, step) in steps) put("${name}Texture", step.texture)
            paint.effect?.flow?.let { put("flowTexture", it) }
        }

    /** The second half of the program. The first is always [VERTEX]. */
    val fragment: String =
        when {
            paint.cuts -> "${START}void main() { o = vec4(0.0); }\n"
            look != null -> look.source
            else -> START + declarations() + steps()
        }

    private fun declarations() =
        buildString {
            for (name in steps.keys) appendLine("uniform sampler2D ${name}Texture;\nuniform vec3 ${name}X, ${name}Y;")
            if (paint.effect?.flow != null) appendLine("uniform sampler2D flowTexture;\nuniform vec3 flowX, flowY;")
            appendLine("uniform vec4 color, effectColor, effectHow, withColor;")
            appendLine("uniform vec3 glowColor, rampDark, rampMiddle, rampLight;")
            appendLine("uniform vec2 effectPush, withBy, fade, dissolve;")
            appendLine("uniform float pushBy, pushMaskBy, effectBy, maskBy, rampAt, light;")
            append(SPOT)
            if (paint.effect != null) append(PAINT)
        }

    /** What a step's texture has here. */
    private fun sample(name: String) = "texture(${name}Texture, ${spot(name)})"

    private fun spot(name: String): String {
        val step = steps.getValue(name)
        val from = (if (step.second) "b" else "a") + if (step.swap) ".yx" else ""
        return "spot($from, ${name}X, ${name}Y)"
    }

    private fun steps() =
        buildString {
            appendLine("void main() {")
            appendLine("  vec2 p = ${spot("main")};")
            if (paint.push != null) {
                appendLine("  vec2 d = (${sample("push")}.rg - 0.5) * pushBy;")
                if (paint.push.mask != null) appendLine("  d *= ${sample("pushMask")}.r * pushMaskBy;")
                appendLine("  p += d;")
            }
            val second = paint.with
            if (second?.by != null) appendLine("  p += (${sample("with")}.rg - 0.5) * withBy;")
            val effect = paint.effect
            if (effect?.flow != null) {
                appendLine("  vec4 w = texture(flowTexture, a);")
                appendLine("  vec4 e = texture(effectTexture, spot(spot(w.xy, flowX, flowY), effectX, effectY)) * effectColor;")
                appendLine("  p += (e.xy - 0.5) * effectPush * w.z;")
            } else if (effect != null) {
                appendLine("  vec4 e = ${sample("effect")} * effectColor;")
                appendLine("  p += (e.xy - 0.5) * effectPush;")
            }
            if (paint.fade != null) {
                appendLine("  p.y *= fade.x;")
                appendLine("  vec4 t = mix(texture(mainTexture, p), texture(mainTexture, p + vec2(0.0, fade.x)), fade.y);")
            } else {
                appendLine("  vec4 t = texture(mainTexture, p);")
            }
            kind("t", steps.getValue("main").kind)
            if (second != null && (second.by == null || paint.dissolvesWithSecond)) {
                appendLine("  vec4 s = ${sample("with")};")
                kind("s", second.kind)
                if (second.color != null) appendLine("  s *= withColor;")
                if (second.by == null) appendLine(if (second.adds) "  t += s;" else "  t *= s;")
            }
            if (paint.ramp != null) {
                appendLine("  float v = t.r;")
                appendLine("  t.rgb = v < rampAt ? mix(rampDark, rampMiddle, v / max(rampAt, 0.001))")
                appendLine("    : mix(rampMiddle, rampLight, (v - rampAt) / max(1.0 - rampAt, 0.001));")
            }
            if (paint.dissolve != null) appendLine("  float k = ${if (paint.dissolvesWithSecond) "s" else "t"}.a;")
            if (paint.color != null) appendLine("  t *= color;")
            if (paint.points) appendLine("  t *= tinted;")
            if (paint.glow != null) appendLine("  t.rgb += ${sample("glow")}.rgb * glowColor * t.a;")
            if (effect != null) {
                val share =
                    when {
                        effect.flow != null -> "w.z"
                        effect.share == "mask" -> "${sample("mask")}.r * effectBy"
                        else -> "t.a"
                    }
                appendLine("  t.rgb = paint(t.rgb, e, effectHow, $share);")
            }
            if (paint.mask != null && effect?.share != "mask") {
                val part = if (paint.mask.whole) (if (paint.mask.fades) ".a" else "") else ".r"
                appendLine("  t${if (paint.mask.fades) ".a" else ""} *= ${sample("mask")}$part;")
            }
            if (paint.dissolve != null) appendLine("  t.a *= smoothstep(dissolve.x, dissolve.x + dissolve.y, k);")
            if (paint.ready) appendLine("  t.rgb = (t.rgb + light) * t.a;")
            if (paint.darkens) appendLine("  t.rgb = mix(vec3(1.0), t.rgb, t.a);")
            if (paint.even) appendLine("  t.a = color.a;")
            if (paint.solid) appendLine("  t.a = 1.0;")
            appendLine("  o = t;")
            appendLine("}")
        }

    private fun StringBuilder.kind(
        name: String,
        kind: Int,
    ) {
        when (kind) {
            1 -> appendLine("  $name.a = $name.r;")
            2 -> appendLine("  $name = vec4($name.a);")
            3 -> appendLine("  $name = vec4(dot($name.rgb, vec3(0.299, 0.587, 0.114)));")
        }
    }

    /**
     * The numbers for a moment in the scene, by their names in the program.
     *
     * @param seconds how long the scene has been shown. Textures move on whatever happens in the scene.
     */
    fun numbers(
        moment: Double,
        seconds: Double,
    ): Map<String, FloatArray> =
        when {
            paint.cuts -> emptyMap()
            look != null -> look.numbers(seconds) + ("part" to (paint.part?.at(moment) ?: WHOLE))
            else ->
                buildMap {
                    for ((name, step) in steps) numbers(name, step, moment, seconds)
                    for ((name, numbers) in listOf("color" to paint.color, "fade" to paint.fade, "dissolve" to paint.dissolve)) {
                        if (numbers != null) put(name, numbers.at(moment))
                    }
                    put("light", paint.light?.at(moment) ?: NOTHING)
                    paint.ramp?.forEach { (name, numbers) -> put("ramp${name.replaceFirstChar(Char::uppercase)}", numbers.at(moment)) }
                }
        }

    private fun MutableMap<String, FloatArray>.numbers(
        name: String,
        step: PaintTexture,
        moment: Double,
        seconds: Double,
    ) {
        place(name, step.place(moment, seconds, tiles(step.texture)))
        if (step.flow != null) place("flow", step.flowPlace(moment, seconds))
        val own = listOf("Color" to step.color, "By" to step.by, "How" to step.how, "Push" to step.push)
        for ((what, numbers) in own) if (numbers != null) put(name + what, numbers.at(moment))
    }

    private fun MutableMap<String, FloatArray>.place(
        name: String,
        place: Affine,
    ) = with(place) {
        put("${name}X", floatArrayOf(ax, bx, cx))
        put("${name}Y", floatArrayOf(ay, by, cy))
    }

    /** From a place on the mesh to one on the texture. */
    private fun PaintTexture.place(
        moment: Double,
        seconds: Double,
        tiles: Pair<Boolean, Boolean>,
    ): Affine {
        val (wide, high, right, up) = part.at(moment)
        val start = Affine.size(wide, high, 0f, 0f).then(Affine.move(right, up))
        if (size != null && move != null) {
            // An effect stretches, turns and moves. With a flow map its own part of the texture doesn't count.
            val (width, height, middleX, middleY) = size.at(moment)
            val (angle, turning, aroundX, aroundY) = turn?.at(moment) ?: STILL
            val (x, y, movingX, movingY) = move.at(moment)
            return (if (flow == null) start else Affine.NONE)
                .then(Affine.size(width, height, middleX, middleY))
                .then(Affine.turn(angleAfter(angle, turning, seconds), aroundX, aroundY))
                .then(Affine.move(x + after(movingX, seconds, tiles.first), y + after(movingY, seconds, tiles.second)))
        }
        val (angle, turning) = turn?.at(moment) ?: STILL
        val (movingX, movingY) = roll?.at(moment) ?: STILL
        return start
            .then(Affine.turn(angleAfter(angle, turning, seconds), MIDDLE, MIDDLE))
            .then(Affine.move(after(movingX, seconds, tiles.first), after(movingY, seconds, tiles.second)))
    }

    /** From what the flow map says to a place on the effect. */
    private fun PaintTexture.flowPlace(
        moment: Double,
        seconds: Double,
    ): Affine {
        val (width, height, middleX, middleY) = flowSize?.at(moment) ?: SAME_SIZE
        val (x, y, movingX, movingY) = flowMove?.at(moment) ?: STILL
        val tiles = tiles(texture)
        return Affine
            .size(width, height, middleX, middleY)
            .then(Affine.move(x + after(movingX, seconds, tiles.first), y + after(movingY, seconds, tiles.second)))
    }

    /** How far something has moved. Where the texture goes on, whole ones don't count, which keeps the numbers small. */
    private fun after(
        speed: Float,
        seconds: Double,
        tiles: Boolean,
    ): Float = (speed * seconds).let { if (tiles) it.mod(1.0) else it }.toFloat()

    private fun angleAfter(
        angle: Float,
        speed: Float,
        seconds: Double,
    ): Float = (angle + speed * seconds).mod(2 * PI).toFloat()

    companion object {
        private const val MIDDLE = 0.5f
        private val NOTHING = floatArrayOf(0f)
        private val WHOLE = floatArrayOf(1f, 1f, 0f, 0f)
        private val STILL = floatArrayOf(0f, 0f, 0.5f, 0.5f)
        private val SAME_SIZE = floatArrayOf(1f, 1f, 0.5f, 0.5f)

        private val START =
            """
            #version 300 es
            precision highp float;
            in vec2 a, b;
            in vec4 tinted;
            out vec4 o;

            """.trimIndent()

        private const val SPOT = "vec2 spot(vec2 p, vec3 x, vec3 y) { return vec2(dot(x, vec3(p, 1.0)), dot(y, vec3(p, 1.0))); }\n"

        /** Paints `e` over `base`. The four numbers in `how` are how much to add, multiply, overlay and cover. */
        private val PAINT =
            """
            vec3 paint(vec3 base, vec4 e, vec4 how, float share) {
              vec3 c = how.w > 0.0 ? mix(base, e.rgb, clamp(e.a * how.w, 0.0, 1.0)) : base;
              c += e.rgb * c * how.y + e.rgb * how.x;
              if (how.z > 0.0) {
                vec3 dark = 2.0 * c * e.rgb;
                vec3 light = 1.0 - 2.0 * (1.0 - c) * (1.0 - e.rgb);
                c = mix(base, mix(dark, light, step(0.5, c)), how.z);
              }
              return mix(base, c, clamp(share, 0.0, 1.0));
            }

            """.trimIndent()

        /**
         * Puts the points of a mesh where they are at a moment. If they were recorded, that is in a texture, see
         * read_recording in tools/model_motion.py. Its upper row comes last here.
         *
         * `tape` has how many points there are, or 0 if nothing was recorded, the texture's width and height, and how
         * many rows it is to the second half of the numbers.
         */
        val VERTEX =
            """
            #version 300 es
            precision highp float;
            precision highp int;
            uniform vec4 place0, place1, place2, view;
            uniform highp sampler2D recording;
            uniform ivec4 tape;
            uniform ivec2 frames;
            uniform float between;
            layout(location = 0) in vec3 at;
            layout(location = 1) in vec2 uv;
            layout(location = 2) in vec2 uv2;
            layout(location = 3) in vec4 tint;
            layout(location = 4) in float number;
            out vec2 a, b;
            out vec4 tinted;
            vec4 read(int i, int row) {
              return texelFetch(recording, ivec2(i % tape.y, tape.z - 1 - row - i / tape.y), 0);
            }
            vec3 moved(int frame) {
              int i = frame * tape.x + clamp(int(number * float(tape.x)), 0, tape.x - 1);
              vec4 first = read(i, 0);
              vec4 second = read(i, tape.w);
              vec3 off = vec3(first.x + first.y / 255.0, second.x + second.y / 255.0, first.z + first.w / 255.0) - 0.5;
              float range = floor((second.z + second.w / 255.0) * 255.0 + 0.5);
              return off * vec3(-1.0, 1.0, 1.0) * (range - 1.0) * 0.02;
            }
            void main() {
              vec3 here = at;
              if (tape.x > 0) here += mix(moved(frames.x), moved(frames.y), between);
              vec4 p = vec4(here, 1.0);
              a = uv;
              b = uv2;
              tinted = tint;
              gl_Position = vec4(dot(place0, p) * view.x + view.y, dot(place2, p) * view.z + view.w, -dot(place1, p) / 16.0, 1.0);
            }

            """.trimIndent()
    }
}
