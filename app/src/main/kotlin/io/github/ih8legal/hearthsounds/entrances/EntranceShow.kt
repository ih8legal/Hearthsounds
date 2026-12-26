package io.github.ih8legal.hearthsounds.entrances

import kotlin.math.min
import kotlin.random.Random

/** Gets what has to be painted at a moment, the first thing first. */
interface EntrancePainter {
    /**
     * Paints a mesh.
     *
     * @param thing its number in the list
     * @param place the first three rows of its matrix
     * @param tone a color to multiply it with
     */
    fun mesh(
        thing: Int,
        place: FloatArray,
        tone: FloatArray,
    )

    /**
     * Paints the squares of all particles of a thing.
     *
     * @param corners four for each square, and [CORNER] numbers for each corner: its place on the board, the one on its
     * texture, and its color. They are overwritten after this.
     */
    fun squares(
        thing: Int,
        corners: FloatArray,
        count: Int,
    )

    companion object {
        const val CORNER = 9
    }
}

/** An entrance while it is played. It only goes forward. */
class EntranceShow(
    val entrance: Entrance,
    random: Random = Random,
) {
    private var now = 0.0
    private val clouds: Map<Int, ParticleCloud>
    private val faces = HashMap<Int, FaceMaker>()
    private val others: Set<Int>
    private var corners = FloatArray(0)
    private val place = FloatArray(12)
    private val tone = FloatArray(4)

    init {
        val things = entrance.things
        clouds =
            things.withIndex().mapNotNull { (i, thing) ->
                val system = thing.system ?: return@mapNotNull null
                val starts = thing.plays?.get(0)?.toDouble()
                i to ParticleCloud(system, thing::place, starts, thing.plays?.get(1)?.toDouble(), Random(random.nextInt()))
            }.toMap()
        for ((i, cloud) in clouds) {
            faces[i] = FaceMaker(things[i].face ?: ParticleFace(mode = 0), things[i].system?.sheet)
            cloud.subs = things[i].subs.mapNotNull { sub -> clouds[sub.system]?.let { sub to it } }
        }
        others = clouds.keys.filterTo(mutableSetOf()) { things[it].plays == null }
    }

    /** Lets everything go on until a moment, in seconds since it began. */
    fun goTo(moment: Double) {
        while (now < moment) {
            val next = min(now + STEP, moment)
            for (i in others) clouds.getValue(i).step(next, ((next - now) * (entrance.things[i].system?.pace ?: 1f)).toFloat())
            for ((i, cloud) in clouds) if (i !in others) cloud.go(next)
            now = next
        }
    }

    fun paint(painter: EntrancePainter) {
        for ((i, thing) in entrance.things.withIndex()) {
            if (!thing.isThere(now)) continue
            if (thing.follows != null) {
                val count = clouds.getValue(thing.follows).ribbons { squares -> room(squares) }
                if (count > 0) painter.squares(i, corners, count)
                continue
            }
            val cloud = clouds[i]
            if (cloud == null) {
                painter.mesh(i, thing.place(now), WHITE)
                continue
            }
            val gone = thing.plays?.get(2)
            if (cloud.count == 0 || (gone != null && now >= gone)) continue
            val face = faces.getValue(i)
            if (thing.mesh != null) {
                for (n in 0 until cloud.count) {
                    face.place(cloud, n, place)
                    cloud.colorOf(n, tone)
                    painter.mesh(i, place, tone)
                }
            } else {
                val count = face.squares(cloud, room(cloud.count))
                if (count > 0) painter.squares(i, corners, count)
            }
        }
    }

    /** The corners, with enough room for so many squares. */
    private fun room(squares: Int): FloatArray {
        val needed = squares * 4 * EntrancePainter.CORNER
        if (corners.size < needed) corners = FloatArray(needed * 3 / 2)
        return corners
    }

    private companion object {
        const val STEP = 1 / 60.0
        val WHITE = floatArrayOf(1f, 1f, 1f, 1f)
    }
}
