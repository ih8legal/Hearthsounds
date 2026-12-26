package io.github.ih8legal.hearthsounds.art

/**
 * The program that draws a [Look], and the numbers it needs for each moment. It does the same as the game's own two
 * programs, "UberGoldenCard" for layers and "GoldenPortraitUber" for effects.
 *
 * It is written in AGSL, Android's language for this, which can't pick a texture by its number. So the program is put
 * together from the layers or effects that the look has. Things in the scenes of diamond cards can have a look too, and
 * those are drawn with OpenGL. Its language only has other words for the same.
 *
 * @param forModel if it is for a thing in a scene. The place on the picture comes with the mesh then.
 * @param isSolid if nothing can be seen through that thing, whatever the picture's alpha says
 * @param size the width and height of a texture in pixels, by its number
 */
class LookShader(
    private val look: Look,
    private val forModel: Boolean = false,
    private val isSolid: Boolean = true,
    private val size: (Int) -> Pair<Int, Int> = { 1 to 1 },
) {
    private val layers = look.layers.withIndex().filter { it.value.texture != null }
    private val effects = look.effects.withIndex().filter { it.value.texture != null }

    /** The names of the textures in the program. */
    val textures: Map<String, Int> =
        buildMap {
            put("picture", look.main)
            look.mask?.let { put("mask", it) }
            for ((i, layer) in layers) {
                put("texture$i", checkNotNull(layer.texture))
                layer.flow?.let { put("flow$i", it) }
            }
            for ((i, effect) in effects) {
                put("texture$i", checkNotNull(effect.texture))
                effect.flow?.let { put("flow$i", it) }
            }
        }

    val source: String =
        buildString {
            if (forModel) append(MODEL_START)
            for (name in textures.keys) appendLine("uniform ${if (forModel) "sampler2D" else "shader"} $name;")
            // Where the drawing starts on the picture, and how large a pixel is there. Or which part of the picture it is.
            appendLine("uniform float4 ${if (forModel) "part" else "window"};")
            val count = maxOf(look.layers.size, look.effects.size)
            if (count > 0) {
                appendLine("uniform float3 place[${2 * count}];")
                appendLine("uniform float3 flowPlace[${2 * count}];")
                appendLine("uniform float4 color[$count];")
            }
            if (look.layers.isNotEmpty()) {
                appendLine("uniform float4 share[$count];")
                appendLine("uniform float4 blend[$count];")
                appendLine("uniform float4 push[$count];")
                append(PAINT)
            }
            appendLine(if (forModel) "void main() {" else "half4 main(float2 at) {")
            appendLine(if (forModel) "  float2 uv = a * part.xy + part.zw;" else "  float2 uv = window.xy + at * window.zw;")
            appendLine("  float3 here = float3(uv, 1.0);")
            appendLine("  float4 m = ${look.mask?.let { sample("mask", it, "uv") } ?: "float4(1.0)"};")
            if (layers.isNotEmpty()) {
                layered()
            } else if (effects.isNotEmpty()) {
                effects()
            } else {
                appendLine("  float4 whole = ${picture("uv")};")
                appendLine("  float3 c = whole.rgb;")
            }
            if (forModel) {
                appendLine("  o = float4(clamp(c, 0.0, 1.0), ${if (isSolid) "1.0" else "whole.a"});")
            } else {
                appendLine("  return half4(half3(clamp(c, 0.0, 1.0)), 1.0);")
            }
            appendLine("}")
        }

    private fun sample(
        name: String,
        texture: Int,
        at: String,
    ): String {
        if (forModel) return "texture($name, $at)"
        val (width, height) = size(texture)
        return "float4($name.eval(($at) * float2($width.0, $height.0)))"
    }

    private fun picture(at: String) = sample("picture", look.main, at)

    private fun placed(
        rows: String,
        i: Int,
        at: String,
    ) = "float2(dot($rows[${2 * i}], $at), dot($rows[${2 * i + 1}], $at))"

    /** What a layer or effect has here, in `t$i`, and how strongly its flow map shows it, in `f$i`. */
    private fun StringBuilder.look(
        i: Int,
        texture: Int,
        flow: Int?,
        moved: String,
    ) {
        appendLine("  float2 p$i = ${placed("place", i, "here")}$moved;")
        appendLine("  float f$i = 1.0;")
        if (flow != null) {
            appendLine("  float4 w$i = ${sample("flow$i", flow, "p$i")};")
            appendLine("  p$i = ${placed("flowPlace", i, "float3(w$i.xy, 1.0)")};")
            appendLine("  f$i = w$i.z;")
        }
        appendLine("  float4 t$i = ${sample("texture$i", texture, "p$i")};")
    }

    private fun StringBuilder.layered() {
        appendLine("  float2 below = float2(0.0);") // how far the layers push what is below them
        appendLine("  float2 bend = float2(0.0);") // and the picture
        for ((i, layer) in layers.asReversed()) {
            look(i, checkNotNull(layer.texture), layer.flow, " + below * 0.001")
            appendLine("  t$i.a *= f$i;")
            appendLine("  float m$i = min(dot(m, share[$i]), 1.0) * t$i.a;")
            appendLine("  bend += t$i.xy * push[$i].xy * m$i${if (i > 0) " * m$i" else ""};")
            appendLine("  below += t$i.xy * push[$i].zw * m$i${if (i > 1) " * m$i" else ""};")
        }
        appendLine("  float4 whole = ${picture("uv + bend * 0.001")};")
        appendLine("  float4 b = whole;")
        for ((i, _) in layers) appendLine("  b = paint(b, t$i * color[$i], m$i, blend[$i]);")
        appendLine("  float3 c = b.rgb;")
    }

    private fun StringBuilder.effects() {
        val here = effects.associate { it.index to it.value }
        appendLine("  float shift = 0.0;")
        for ((i, effect) in effects) {
            look(i, checkNotNull(effect.texture), effect.flow, "")
            if (i < 3) appendLine("  t$i = abs(${effect.invert} - t$i);")
            if (effect.push != 0f) appendLine("  shift += (t$i.r - 0.5) * m[$i] * float(${effect.push});")
            appendLine("  t$i *= f$i;")
        }

        /** The light of an effect, if there is any. */
        fun light(i: Int) = if (i in here) "t$i.rgb * color[$i].rgb * m[$i]" else "float3(0.0)"
        appendLine("  float3 a = ${light(0)};")
        appendLine("  float3 b = ${light(1)};")
        appendLine("  a = mix((a + b) * 0.5, a * b, float(${look.mix[0]}));")
        if (!look.thirdCovers) {
            appendLine("  b = ${light(2)};")
            appendLine("  a = mix((a + b) * 0.5, a * b, float(${look.mix[1]}));")
        }
        val where = if (look.thirdCovers) "m.r + m.g" else "m.r + m.g + m.b"
        appendLine("  float4 whole = ${picture("uv + shift * float2(${look.warp[0]}, ${look.warp[1]})")};")
        appendLine("  float3 c = whole.rgb;")
        appendLine("  c += clamp($where, 0.0, 1.0) * (a + float(${look.glow}));")
        if (look.thirdCovers && 2 in here) appendLine("  c = mix(c, t2.rgb * color[2].rgb, t2.a * m.b * color[2].a);")
        if (3 in here) {
            appendLine("  c = clamp(c, 0.0, 1.0);")
            appendLine("  float3 d = t3.rgb * color[3].rgb;")
            appendLine(if (look.fourthAdds) "  c += d * m.a * color[3].a;" else "  c = mix(c, d, t3.a * m.a * color[3].a);")
        }
    }

    /** The numbers for a moment, by their names in the program. */
    fun numbers(seconds: Double): Map<String, FloatArray> =
        when {
            look.layers.isNotEmpty() -> layerNumbers(seconds)
            look.effects.isNotEmpty() -> effectNumbers(seconds)
            else -> emptyMap()
        }

    private fun layerNumbers(seconds: Double): Map<String, FloatArray> {
        var last = Affine.NONE
        val places =
            look.layers.map { layer ->
                layer.place(seconds, last).also { last = it }
            }
        return mapOf(
            "place" to rows(places),
            "flowPlace" to rows(look.layers.map { it.flowPlace(seconds) }),
            "color" to look.layers.numbers(4) { layer -> layer.color.at(seconds).let { c -> FloatArray(4) { c[it] * c[3] } } },
            "share" to look.layers.numbers(4) { it.mask.at(seconds) },
            "blend" to look.layers.numbers(4) { it.blend.at(seconds) },
            "push" to look.layers.numbers(4) { it.push.at(seconds) },
        )
    }

    private fun effectNumbers(seconds: Double): Map<String, FloatArray> =
        mapOf(
            "place" to rows(look.effects.map { it.place(seconds) }),
            "flowPlace" to rows(look.effects.map { it.flowPlace(seconds) }),
            "color" to
                look.effects.withIndex().toList().numbers(4) { (i, effect) ->
                    // An effect that covers the picture keeps its color and only covers it less.
                    val covers = i == 3 || (i == 2 && look.thirdCovers)
                    val strength = effect.strength(seconds)
                    FloatArray(4) { effect.color[it] * if (covers && it < 3) 1f else strength }
                },
        )

    private fun rows(places: List<Affine>): FloatArray =
        places.numbers(6) { with(it) { floatArrayOf(ax, bx, cx, ay, by, cy) } }

    /** Puts [each] numbers for every layer or effect into one array. */
    private fun <T> List<T>.numbers(
        each: Int,
        of: (T) -> FloatArray,
    ): FloatArray {
        val all = FloatArray(size * each)
        for ((i, one) in withIndex()) of(one).copyInto(all, i * each)
        return all
    }

    private companion object {
        val MODEL_START =
            """
            #version 300 es
            precision highp float;
            #define float2 vec2
            #define float3 vec3
            #define float4 vec4
            in vec2 a;
            out vec4 o;

            """.trimIndent()

        /** Paints `p` over `base`. The four numbers in `how` are how much to add, multiply, overlay and cover. */
        val PAINT =
            """
            float4 paint(float4 base, float4 p, float share, float4 how) {
              float4 c = how.w > 0.0 ? mix(base, p, clamp(p.a * how.w, 0.0, 1.0)) : base;
              c += p * c * how.y + p * how.x;
              if (how.z > 0.0) {
                float4 dark = 2.0 * c * p;
                float4 light = 1.0 - 2.0 * (1.0 - c) * (1.0 - p);
                c = mix(base, mix(dark, light, step(0.5, c)), how.z);
              }
              return mix(base, c, share);
            }

            """.trimIndent()
    }
}
