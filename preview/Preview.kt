// Scratch: plays an entrance with the app's own code, and writes down everything that would be painted.
package io.github.ih8legal.hearthsounds.entrances

import io.github.ih8legal.hearthsounds.models.ModelProgram
import kotlinx.serialization.json.*
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.random.Random

fun main(args: Array<String>) {
    val json = Json { ignoreUnknownKeys = true }
    for (arg in args) {
        val (from, to, times) = arg.split("|")
        val entrance = json.decodeFromString<Entrance>(File(from).readText())
        val began = System.nanoTime()
        val programs = entrance.things.map { ModelProgram(it.paint) { n -> entrance.texture(n).let { t -> t.tilesAcross to t.tilesUp } } }
        val floats = java.io.ByteArrayOutputStream()
        var offset = 0
        val show = EntranceShow(entrance, Random(7))
        val moments = if (times.startsWith("n")) { val n = times.drop(1).toInt(); (1..n).map { entrance.length * it / n.toDouble() } } else times.split(",").map(String::toDouble)
        var most = 0
        val frames = buildJsonArray {
            for (moment in moments) {
                show.goTo(moment)
                addJsonObject {
                    put("time", moment)
                    entrance.shade?.let { put("shade", JsonArray(it.at(moment).map(::JsonPrimitive))) }
                    put("card", if (entrance.card.isThere(moment)) JsonArray(entrance.card.place(moment).map(::JsonPrimitive)) else JsonNull)
                    putJsonArray("draws") {
                        fun numbers(i: Int) = JsonObject(programs[i].numbers(moment, moment).mapValues { (_, v) -> JsonArray(v.map(::JsonPrimitive)) })
                        show.paint(object : EntrancePainter {
                            override fun mesh(thing: Int, place: FloatArray, tone: FloatArray) { addJsonObject { put("thing", thing); put("place", JsonArray(place.map(::JsonPrimitive))); put("tone", JsonArray(tone.map(::JsonPrimitive))); put("numbers", numbers(thing)); entrance.things[thing].bones?.let { all -> put("bones", JsonArray(all.flatMap { (it?.at(moment) ?: FloatArray(12)).toList() }.map(::JsonPrimitive))) } } }
                            override fun squares(thing: Int, corners: FloatArray, count: Int) {
                                val size = count * 4 * EntrancePainter.CORNER; most += count
                                val b = ByteBuffer.allocate(size * 4).order(ByteOrder.LITTLE_ENDIAN); for (k in 0 until size) b.putFloat(corners[k]); floats.write(b.array())
                                addJsonObject { put("thing", thing); put("offset", offset); put("count", count); put("numbers", numbers(thing)) }; offset += size
                            }
                        })
                    }
                }
            }
        }
        val out = buildJsonObject {
            put("vertex", ModelProgram.VERTEX); put("vertexWithBones", ModelProgram.VERTEX_WITH_BONES)
            putJsonArray("programs") { for (p in programs) addJsonObject { put("fragment", p.fragment); putJsonObject("textures") { p.textures.forEach { (k, v) -> put(k, v) } } } }
            put("frames", frames)
        }
        File("$to.json").writeText(out.toString()); File("$to.bin").writeBytes(floats.toByteArray())
        println("PLAYED $from ${moments.size} moments, $most squares, ${(System.nanoTime() - began) / 1000000} ms")
    }
}
