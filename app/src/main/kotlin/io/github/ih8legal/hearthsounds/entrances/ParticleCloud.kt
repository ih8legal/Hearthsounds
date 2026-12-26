package io.github.ih8legal.hearthsounds.entrances

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.random.Random

/**
 * The particles of one system, and what becomes of them. This does the same as the game's engine, as far as it matters
 * for entrances. It only goes forward, step by step.
 *
 * @param place the matrix of the system's place at a moment
 * @param starts when it begins, or null if only other particles start it
 * @param stops when it makes no new ones, or null if that is up to itself
 */
internal class ParticleCloud(
    private val about: ParticleSystem,
    private val place: (Double) -> FloatArray,
    private val starts: Double?,
    private val stops: Double?,
    private val random: Random,
) {
    /** What starts at its particles, and which system that is. */
    var subs: List<Pair<SubSystem, ParticleCloud>> = emptyList()

    var count = 0
        private set

    /** For each particle one row, see below. */
    private var rows = FloatArray(0)
    private var seeds = IntArray(0)

    /** Where the particles were that have a ribbon behind them, and the ribbons whose particles are gone. */
    private var trails = arrayOfNulls<Trail>(0)
    private val loose = ArrayList<LooseTrail>()
    private val ribbon = about.trail?.let(::Ribbon)
    private var clock = 0f

    private val beginnings = Beginnings(about.shape, random)
    private val waits = about.delay?.at(0f, random.nextFloat()) ?: 0f
    private var now = starts ?: 0.0
    private var owed = 0f
    private var spot = Spot(place(now))
    private var before = spot

    // These are only here so that they don't have to be made again and again.
    private val begin = FloatArray(6)
    private val extra = FloatArray(3)
    private val pushed = FloatArray(3)
    private val noise = FloatArray(3)
    private val shades = FloatArray(4)
    private val own = FloatArray(4)

    init {
        // It looks as if it had been running for a while.
        if (starts != null && about.warm) {
            now = starts - about.lasts / about.pace
            pass(starts, first = now)
        }
    }

    /** Lets time go by until a moment. */
    fun go(to: Double) {
        if (starts != null && to > now) pass(to, first = if (about.warm) starts - about.lasts / about.pace else starts)
    }

    private fun pass(
        to: Double,
        first: Double,
    ) {
        while (now < to) {
            val next = min(now + STEP, to)
            step(next, seconds = ((next - now) * about.pace).toFloat())
            if (stops == null || now < stops) emit(((now - first) * about.pace).toFloat() - waits, ((next - first) * about.pace).toFloat() - waits, next)
            now = next
        }
    }

    /** Moves everything that is there. Systems that only others start have to be told to do this. */
    fun step(
        moment: Double,
        seconds: Float,
    ) {
        before = spot
        spot = Spot(place(moment))
        clock += seconds
        loose.forEach { it.trail.forget(clock - it.lasts) }
        loose.removeAll { it.trail.count < 2 }
        var i = 0
        while (i < count) {
            val old = rows[i * WIDE + AGE]
            advance(i, seconds)
            for ((sub, other) in subs) if (!sub.dies && sub.picks(i)) other.follow(this, i, old, min(rows[i * WIDE + AGE], rows[i * WIDE + LIFE]), sub.takes)
            if (rows[i * WIDE + AGE] >= rows[i * WIDE + LIFE]) {
                for ((sub, other) in subs) if (sub.dies && sub.picks(i)) other.burst(this, i, sub.takes)
                remove(i)
            } else {
                follow(i)
                i++
            }
        }
    }

    /** Lets the ribbon behind a particle go on to where it is now. */
    private fun follow(i: Int) {
        val trail = trails[i] ?: return
        placeOf(i, extra)
        trail.add(extra, clock)
        trail.forget(clock - lasts(i))
    }

    /** For how many seconds a ribbon stays where its particle was. */
    private fun lasts(i: Int) = (about.trail?.life?.at(0f, pick(i, TRAILS + 1)) ?: 0f) * rows[i * WIDE + LIFE]

    private fun SubSystem.picks(i: Int) = likely >= 1 || pick(i, SUBS + system) < likely

    private fun remove(i: Int) {
        val trail = trails[i]
        if (trail != null && about.trail?.dies == false) loose += LooseTrail(trail, lasts(i), wideOf(i), toneOf(i, FloatArray(4)), pick(i, TRAILS + 2))
        count--
        trails[i] = trails[count]
        trails[count] = null
        if (i == count) return
        rows.copyInto(rows, i * WIDE, count * WIDE, (count + 1) * WIDE)
        seeds[i] = seeds[count]
    }

    // New particles

    /** Makes the particles that begin between two times of the system. */
    private fun emit(
        from: Float,
        to: Float,
        moment: Double,
    ) {
        if (to <= 0 || (!about.loops && from >= about.lasts)) return
        val begins = max(from, 0f)
        val ends = if (about.loops) to else min(to, about.lasts)
        val wide = to - from
        val share = (begins / about.lasts).let { if (about.loops) it.mod(1f) else it }

        fun make(
            time: Float,
            which: Float,
        ) {
            val way = if (wide > 0) ((time - from) / wide).coerceIn(0f, 1f) else 1f
            val there = if (about.world && spot !== before) Spot(FloatArray(12) { before.matrix[it] + (spot.matrix[it] - before.matrix[it]) * way }) else spot
            begin(share, begins, which, there, (1 - way) * wide)
        }
        owed += (about.rate?.at(share, random.nextFloat()) ?: 0f) * (ends - begins)
        about.far?.let { owed += it.at(share, random.nextFloat()) * length(spot.x - before.x, spot.y - before.y, spot.z - before.z) }
        val whole = floor(owed + NEARLY).toInt()
        owed -= whole
        for (i in 0 until whole) make(begins + (ends - begins) * (i + random.nextFloat()) / whole, 0f)
        bursts(begins, ends) { time, number -> for (i in 0 until number) make(time, i / number.toFloat()) }
    }

    /** Tells which bursts there are between two times, and how many particles each has. */
    private fun bursts(
        from: Float,
        to: Float,
        onBurst: (Float, Int) -> Unit,
    ) {
        for (burst in about.bursts) {
            val first = if (about.loops) floor(from / about.lasts).toInt() else 0
            val last = if (about.loops) floor(to / about.lasts).toInt() else 0
            for (round in first..last) {
                val begins = round * about.lasts + burst.at
                val every = burst.every
                val most = if (burst.times == 0) Int.MAX_VALUE else burst.times
                var k = if (every > 0) max(0, floor((from - begins) / every).toInt()) else 0
                while (k < most) {
                    val time = begins + k * every
                    if (time >= to || time >= (round + 1) * about.lasts) break
                    if (time >= from && random.nextFloat() < burst.likely) {
                        onBurst(time, burst.count.at((burst.at / about.lasts).coerceIn(0f, 1f), random.nextFloat()).let { it + 0.5f }.toInt())
                    }
                    if (every <= 0) break
                    k++
                }
            }
        }
    }

    /** Makes the particles that begin while one of another system flies. */
    private fun follow(
        other: ParticleCloud,
        i: Int,
        from: Float,
        to: Float,
        takes: Int,
    ) {
        val begins = from - waits
        val ends = min(to - waits, if (about.loops) Float.MAX_VALUE else about.lasts)
        if (ends <= 0 || begins >= ends) return
        val share = (begins / about.lasts).mod(1f)
        val rate = about.rate?.at(share, other.pick(i, RATE)) ?: 0f
        val phase = other.pick(i, PHASE)
        val whole = floor(rate * ends + phase).toInt() - floor(rate * max(begins, 0f) + phase).toInt()
        for (n in 0 until whole) startAt(other, i, share, 0f, takes, (ends - begins) * random.nextFloat())
        bursts(max(begins, 0f), ends) { _, number -> for (n in 0 until number) startAt(other, i, share, n / number.toFloat(), takes, 0f) }
    }

    /** Makes the particles that begin where one of another system is over. */
    private fun burst(
        other: ParticleCloud,
        i: Int,
        takes: Int,
    ) = bursts(0f, max(about.lasts, 0.001f)) { _, number -> for (n in 0 until number) startAt(other, i, 0f, n / number.toFloat(), takes, 0f) }

    private fun startAt(
        other: ParticleCloud,
        i: Int,
        share: Float,
        which: Float,
        takes: Int,
        age: Float,
    ) {
        val there = FloatArray(12) { spot.matrix[it] }
        other.placeOf(i, extra)
        for (n in 0 until 3) there[n * 4 + 3] = extra[n]
        val new = begin(share, 0f, which, Spot(there), age, fromOther = true)
        if (new < 0) return
        val row = new * WIDE
        if (takes and COLOR != 0) {
            other.colorOf(i, own)
            for (c in 0 until 4) rows[row + RED + c] *= own[c]
        }
        if (takes and SIZE != 0) {
            for (axis in 0 until 3) rows[row + WIDTH + axis] *= other.sizeOf(i, axis)
        }
        if (takes and TURN != 0) for (axis in 0 until 3) rows[row + TURN_X + axis] += other.rows[i * WIDE + TURN_X + axis]
    }

    /**
     * Makes a new particle, and gives its number, or -1 if there are too many already.
     *
     * @param share how much of the system's time is over
     * @param there where the system is when that happens
     * @param age how old it already is now
     * @param fromOther it begins somewhere else than its system
     */
    private fun begin(
        share: Float,
        seconds: Float,
        which: Float,
        there: Spot,
        age: Float,
        fromOther: Boolean = false,
    ): Int {
        if (count >= about.most) return -1
        val i = count++
        if (seeds.size < count) {
            val room = min(max(16, seeds.size * 2), about.most)
            seeds = seeds.copyOf(room)
            rows = rows.copyOf(room * WIDE)
            trails = trails.copyOf(room)
        }
        seeds[i] = random.nextInt()
        val row = i * WIDE
        beginnings.next(seconds, which, begin)
        val speed = about.speed.at(share, pick(i, SPEED))
        for (n in 0 until 3) begin[3 + n] *= speed
        if (about.world || fromOther) {
            there.place(begin)
            there.turn(begin, 3, unitOf(there))
            if (!about.world) { // It began somewhere else, but goes where its own system does.
                for (n in 0 until 3) begin[n] -= spot.matrix[n * 4 + 3]
                spot.turnBack(begin, 0, 1 / unitOf(spot))
                spot.turnBack(begin, 3, 1 / unitOf(spot))
            }
        } else if (about.onlyShapeScales) {
            for (n in 0 until 3) begin[n] *= there.sizes[n]
        }
        about.inherits?.takeIf { about.world && !it.always }?.let {
            val much = it.share.at(0f, pick(i, INHERITS)) / STEP.toFloat()
            begin[3] += (spot.x - before.x) * much
            begin[4] += (spot.y - before.y) * much
            begin[5] += (spot.z - before.z) * much
        }
        begin.copyInto(rows, row + X)
        begin.copyInto(rows, row + ALL_X, 3, 6)
        rows[row + AGE] = 0f
        rows[row + LIFE] = max(about.life.at(share, pick(i, LIVES)), 0.001f)
        val size = about.size
        rows[row + WIDTH] = size.x.at(share, pick(i, SIZES))
        rows[row + WIDTH + 1] = if (size.isOne) rows[row + WIDTH] else size.y.at(share, pick(i, SIZES + 1))
        rows[row + WIDTH + 2] = if (size.isOne) rows[row + WIDTH] else size.z.at(share, pick(i, SIZES + 2))
        val turn = about.turn
        rows[row + TURN_X] = if (turn == null || turn.isOne) 0f else turn.x.at(share, pick(i, TURNS))
        rows[row + TURN_X + 1] = if (turn == null || turn.isOne) 0f else turn.y.at(share, pick(i, TURNS + 1))
        rows[row + TURN_X + 2] = turn?.z?.at(share, pick(i, TURNS + 2)) ?: 0f
        about.color.at(share, pick(i, COLORS), shades)
        shades.copyInto(rows, row + RED)
        about.trail?.let {
            if (!it.ribbon && pick(i, TRAILS) < it.ratio) trails[i] = Trail(it.apart)
            follow(i)
        }
        advance(i, age)
        follow(i)
        return i
    }

    /** How much larger the system makes its particles, and how much faster. */
    private fun unitOf(there: Spot) = if (about.onlyShapeScales) 1f else max(there.size, Spot.TINY)

    /** A number from 0 to 1 that stays the same for a particle. Each purpose has its own. */
    private fun pick(
        i: Int,
        what: Int,
    ): Float {
        var h = seeds[i] + what * -0x61c88647
        h = (h xor (h ushr 16)) * -0x7a143595
        h = (h xor (h ushr 13)) * -0x3d4d51cb
        return ((h xor (h ushr 16)) ushr 8) / (1 shl 24).toFloat()
    }

    // What becomes of them

    private fun advance(
        i: Int,
        seconds: Float,
    ) {
        if (seconds <= 0) return
        val row = i * WIDE
        rows[row + AGE] += seconds
        val share = (rows[row + AGE] / rows[row + LIFE]).coerceAtMost(1f)
        val unit = unitOf(spot)
        about.pulls?.let {
            directions(it, share, i, PULLS, unit)
            for (n in 0 until 3) rows[row + SPEED_X + n] += pushed[n] * seconds
        }
        about.gravity?.let {
            extra[0] = 0f
            extra[1] = -GRAVITY * it.at(share, pick(i, WEIGHT)) * seconds
            extra[2] = 0f
            if (!about.world) spot.turnBack(extra, 0, 1 / unit)
            for (n in 0 until 3) rows[row + SPEED_X + n] += extra[n]
        }
        pushed.fill(0f)
        about.moves?.let {
            directions(it, share, i, MOVES, unit)
            circle(it, share, i, row, seconds)
        }
        about.noise?.let { push(it, share, i, row, seconds) }
        about.brakes?.let { brake(it, share, i, row, seconds, unit) }
        val times = about.moves?.times?.at(share, pick(i, TIMES)) ?: 1f
        for (n in 0 until 3) {
            val all = (rows[row + SPEED_X + n] + pushed[n]) * times
            rows[row + ALL_X + n] = all
            rows[row + X + n] += all * seconds
        }
        turn(i, row, share, seconds)
    }

    /** Puts a speed that goes in a direction of its own into `pushed`, as the particles see it. */
    private fun directions(
        moves: ParticleMoves,
        share: Float,
        i: Int,
        what: Int,
        unit: Float,
    ) {
        pushed[0] = moves.x?.at(share, pick(i, what)) ?: 0f
        pushed[1] = moves.y?.at(share, pick(i, what + 1)) ?: 0f
        pushed[2] = moves.z?.at(share, pick(i, what + 2)) ?: 0f
        if (about.world && !moves.world) spot.turn(pushed, 0, unit)
        if (!about.world && moves.world) spot.turnBack(pushed, 0, 1 / unit)
        val out = moves.out?.at(share, pick(i, what + 3)) ?: return
        val row = i * WIDE
        for (n in 0 until 3) extra[n] = rows[row + X + n] - if (about.world) spot.matrix[n * 4 + 3] else 0f
        extra.toUnit(0)
        for (n in 0 until 3) pushed[n] += extra[n] * out * if (about.world) unit else 1f
    }

    /** Lets a particle go around the middle of its system. */
    private fun circle(
        moves: ParticleMoves,
        share: Float,
        i: Int,
        row: Int,
        seconds: Float,
    ) {
        val orbit = moves.orbit ?: return
        val turn =
            turnOf(
                orbit.x.at(share, pick(i, ORBIT)) * seconds,
                orbit.y.at(share, pick(i, ORBIT + 1)) * seconds,
                orbit.z.at(share, pick(i, ORBIT + 2)) * seconds,
            )
        val middle = FloatArray(3)
        moves.around?.let {
            middle[0] = it.x.at(share, pick(i, ORBIT + 3))
            middle[1] = it.y.at(share, pick(i, ORBIT + 4))
            middle[2] = it.z.at(share, pick(i, ORBIT + 5))
        }
        for (start in intArrayOf(X, SPEED_X)) {
            for (n in 0 until 3) extra[n] = rows[row + start + n] - if (about.world && start == X) spot.matrix[n * 4 + 3] else 0f
            if (about.world) spot.turnBack(extra)
            if (start == X) for (n in 0 until 3) extra[n] -= middle[n]
            val (a, b, c) = Triple(extra[0], extra[1], extra[2])
            for (n in 0 until 3) extra[n] = turn[n * 3] * a + turn[n * 3 + 1] * b + turn[n * 3 + 2] * c
            if (start == X) for (n in 0 until 3) extra[n] += middle[n]
            if (about.world) spot.turn(extra)
            for (n in 0 until 3) rows[row + start + n] = extra[n] + if (about.world && start == X) spot.matrix[n * 4 + 3] else 0f
        }
    }

    private fun push(
        about: ParticleNoise,
        share: Float,
        i: Int,
        row: Int,
        seconds: Float,
    ) {
        val scrolled = (about.scrolls?.at(0f, 0.5f) ?: 0f) * now.toFloat()
        noise.fill(0f)
        var often = about.often
        var strong = 1f
        var all = 0f
        repeat(about.octaves) {
            for (n in 0 until 3) {
                noise[n] += strong * smoothNoise(rows[row + X] * often + n * 31.7f, rows[row + Y] * often + scrolled, rows[row + Z] * often - n * 17.3f)
            }
            all += strong
            strong *= about.weaker
            often *= about.denser
        }
        val calmed = (if (about.calm) 1 / max(about.often, 0.05f) else 1f) * (about.moves?.at(share, pick(i, NOISE + 4)) ?: 1f) / all
        val one = about.strength?.at(share, pick(i, NOISE))
        pushed[0] += noise[0] * calmed * (one ?: about.x?.at(share, pick(i, NOISE + 1)) ?: 0f)
        pushed[1] += noise[1] * calmed * (one ?: about.y?.at(share, pick(i, NOISE + 2)) ?: 0f)
        pushed[2] += noise[2] * calmed * (one ?: about.z?.at(share, pick(i, NOISE + 3)) ?: 0f)
    }

    private fun brake(
        brakes: ParticleBrakes,
        share: Float,
        i: Int,
        row: Int,
        seconds: Float,
        unit: Float,
    ) {
        for (n in 0 until 3) extra[n] = rows[row + SPEED_X + n] + pushed[n]
        val scale = if (about.world) unit else 1f
        if (brakes.damp > 0) {
            val slows = 1 - (1 - brakes.damp).coerceAtLeast(0f).pow(seconds * FRAMES)
            if (brakes.most != null) {
                val most = brakes.most.at(share, pick(i, BRAKES)) * scale
                val speed = length(extra[0], extra[1], extra[2])
                if (speed > most) for (n in 0 until 3) extra[n] *= (speed + (most - speed) * slows) / speed
            } else {
                for ((n, limit) in listOf(brakes.x, brakes.y, brakes.z).withIndex()) {
                    val most = abs(limit?.at(share, pick(i, BRAKES + n)) ?: continue) * scale
                    val speed = abs(extra[n])
                    if (speed > most) extra[n] *= (speed + (most - speed) * slows) / speed
                }
            }
        }
        brakes.drag?.let {
            var drag = it.at(share, pick(i, BRAKES + 3))
            val speed = length(extra[0], extra[1], extra[2])
            if (brakes.bySize) drag *= PI.toFloat() * (max(sizeOf(i, 0), sizeOf(i, 1)) / 2).pow(2)
            if (brakes.bySpeed) drag *= speed * speed
            if (speed > Spot.TINY) for (n in 0 until 3) extra[n] *= max(speed - drag * seconds, 0f) / speed
        }
        for (n in 0 until 3) rows[row + SPEED_X + n] = extra[n] - pushed[n]
    }

    private fun turn(
        i: Int,
        row: Int,
        share: Float,
        seconds: Float,
    ) {
        val way = if (about.flips > 0 && pick(i, FLIPS) < about.flips) -seconds else seconds
        about.spins?.let {
            if (!it.isOne) {
                rows[row + TURN_X] += it.x.at(share, pick(i, SPINS)) * way
                rows[row + TURN_X + 1] += it.y.at(share, pick(i, SPINS + 1)) * way
            }
            rows[row + TURN_X + 2] += it.z.at(share, pick(i, SPINS + 2)) * way
        }
        about.spinsBySpeed?.let {
            val speed = length(rows[row + ALL_X], rows[row + ALL_X + 1], rows[row + ALL_X + 2])
            val fast = ((speed - it.from) / max(it.to - it.from, 0.001f)).coerceIn(0f, 1f)
            rows[row + TURN_X + 2] += it.turn.at(fast, pick(i, SPINS + 3)) * way
        }
    }

    // What they look like now

    private fun shareOf(i: Int) = (rows[i * WIDE + AGE] / rows[i * WIDE + LIFE]).coerceIn(0f, 1f)

    /** Where a particle is on the board. */
    fun placeOf(
        i: Int,
        into: FloatArray,
    ) {
        for (n in 0 until 3) into[n] = rows[i * WIDE + X + n]
        if (about.world) return
        spot.turn(into, 0, unitOf(spot))
        for (n in 0 until 3) into[n] += spot.matrix[n * 4 + 3]
    }

    /** How fast it goes there. */
    fun speedOf(
        i: Int,
        into: FloatArray,
    ) {
        for (n in 0 until 3) into[n] = rows[i * WIDE + ALL_X + n]
        if (!about.world) spot.turn(into, 0, unitOf(spot))
    }

    /** How large it is to one of three sides. The system's own size isn't in that. */
    fun sizeOf(
        i: Int,
        axis: Int,
    ): Float {
        val grows = about.grows ?: return rows[i * WIDE + WIDTH + axis]
        val span = if (axis == 0) grows.x else if (axis == 1) grows.y else grows.z
        return rows[i * WIDE + WIDTH + axis] * span.at(shareOf(i), pick(i, if (grows.isOne) GROWS else GROWS + axis))
    }

    val unit get() = unitOf(spot)

    /** How the system is turned, as three rows of three. */
    val turned get() = spot.turn

    fun turnOf(
        i: Int,
        axis: Int,
    ) = rows[i * WIDE + TURN_X + axis]

    fun colorOf(
        i: Int,
        into: FloatArray,
    ) {
        rows.copyInto(into, 0, i * WIDE + RED, i * WIDE + RED + 4)
        about.fades?.at(shareOf(i), pick(i, FADES), shades) ?: return
        for (c in 0 until 4) into[c] *= shades[c]
    }

    // The ribbons

    /** How wide a particle's ribbon is where its own width is 1. */
    private fun wideOf(i: Int) = if (about.trail?.bySize == true) sizeOf(i, 0) * unit else 1f

    /** The color that a particle's ribbon is multiplied with. */
    private fun toneOf(
        i: Int,
        into: FloatArray,
    ): FloatArray {
        val trail = about.trail ?: return into
        if (trail.tinted) colorOf(i, into) else into.fill(1f)
        trail.fades.at(shareOf(i), pick(i, TRAILS + 3), shades)
        for (c in 0 until 4) into[c] *= shades[c]
        return into
    }

    /**
     * Paints the ribbons, see [Ribbon.paint], and gives how many squares there are.
     *
     * @param room gives something with enough room for so many squares
     */
    fun ribbons(room: (Int) -> FloatArray): Int {
        val ribbon = ribbon ?: return 0
        val whole = about.trail?.ribbon == true
        val into = room(if (whole) count else trails.sumOf { it?.count?.plus(1) ?: 0 } + loose.sumOf { it.trail.count })
        var squares = 0
        if (whole) {
            // From the newest particle to the oldest.
            val order = (0 until count).sortedBy { rows[it * WIDE + AGE] }
            ribbon.clear()
            for (i in order) placeOf(i, extra).also { ribbon.add(extra[0], extra[1], extra[2]) }
            val newest = order.firstOrNull() ?: return 0
            return ribbon.paint(into, 0, 0.5f, wideOf(newest), toneOf(newest, own))
        }
        for (i in 0 until count) {
            val trail = trails[i] ?: continue
            ribbon.clear()
            placeOf(i, extra)
            ribbon.add(extra[0], extra[1], extra[2])
            trail.into(ribbon)
            squares = ribbon.paint(into, squares, pick(i, TRAILS + 2), wideOf(i), toneOf(i, own))
        }
        for (one in loose) {
            ribbon.clear()
            one.trail.into(ribbon)
            squares = ribbon.paint(into, squares, one.pick, one.wide, one.tone)
        }
        return squares
    }

    /** A ribbon whose particle is gone. It stays as wide as it was then, and keeps its color. */
    private class LooseTrail(
        val trail: Trail,
        val lasts: Float,
        val wide: Float,
        val tone: FloatArray,
        val pick: Float,
    )

    /** Whether it is the other way around, to one of three sides. */
    fun isFlipped(
        i: Int,
        axis: Int,
        share: Float,
    ) = share > 0 && pick(i, MIRRORS + axis) < share

    /** Which of the pictures on its texture it shows: how many to the right, and how many down. */
    fun pictureOf(i: Int): Pair<Int, Int> {
        val sheet = about.sheet ?: return 0 to 0
        val share = shareOf(i)
        val count = if (sheet.row == null) sheet.across * sheet.down else sheet.across
        val start = sheet.start?.at(0f, pick(i, PICTURES)) ?: 0f
        val way = start + sheet.frame.at(share, pick(i, PICTURES + 1)) * sheet.cycles
        val frame = floor(way * count + 0.0001f).toInt().coerceAtLeast(0).let { if (sheet.cycles > 1 || start > 0) it % count else min(it, count - 1) }
        val row = if (sheet.row == null) frame / sheet.across else if (sheet.row < 0) (pick(i, PICTURES + 2) * sheet.down).toInt() else sheet.row
        return frame % sheet.across to row
    }

    private companion object {
        const val STEP = 1 / 60.0

        /** Many small steps don't quite add up to a whole particle. */
        const val NEARLY = 0.001f

        /** The engine's own steps when it slows particles down. */
        const val FRAMES = 30f
        const val GRAVITY = 9.81f

        // What is in a row: where a particle is, its own speed, and all of its speed,
        const val X = 0
        const val Y = 1
        const val Z = 2
        const val SPEED_X = 3
        const val ALL_X = 6

        // for how many seconds it has been there, and for how many it will be,
        const val AGE = 9
        const val LIFE = 10

        // its size at the start, its turn, and its color at the start.
        const val WIDTH = 11
        const val TURN_X = 14
        const val RED = 17
        const val WIDE = 21

        // What a particle needs numbers of its own for.
        const val LIVES = 1
        const val SPEED = 2
        const val COLORS = 3
        const val SIZES = 4
        const val TURNS = 7
        const val PULLS = 10
        const val MOVES = 14
        const val ORBIT = 18
        const val NOISE = 24
        const val BRAKES = 29
        const val SPINS = 33
        const val GROWS = 37
        const val FADES = 40
        const val PICTURES = 41
        const val MIRRORS = 44
        const val FLIPS = 47
        const val WEIGHT = 48
        const val TIMES = 49
        const val INHERITS = 50
        const val RATE = 51
        const val PHASE = 52
        const val TRAILS = 53
        const val SUBS = 100

        // What particles can take from the ones that they begin at.
        const val COLOR = 1
        const val SIZE = 2
        const val TURN = 4
    }
}

/** Goes up and down between -1 and 1 without any jumps. */
internal fun smoothNoise(
    x: Float,
    y: Float,
    z: Float,
): Float {
    val (a, b, c) = Triple(floor(x), floor(y), floor(z))

    fun corner(
        i: Int,
        j: Int,
        k: Int,
    ): Float {
        var h = (a.toInt() + i) * 0x1f1f1f1f xor (b.toInt() + j) * 0x5f356495 xor (c.toInt() + k) * 0x2545f491
        h = (h xor (h ushr 15)) * -0x7a143595
        h = h xor (h ushr 13)
        return (h ushr 8) / (1 shl 23).toFloat() - 1
    }

    fun soft(t: Float) = t * t * (3 - 2 * t)

    fun mix(
        from: Float,
        to: Float,
        t: Float,
    ) = from + (to - from) * t
    val (u, v, w) = Triple(soft(x - a), soft(y - b), soft(z - c))
    val low = mix(mix(corner(0, 0, 0), corner(1, 0, 0), u), mix(corner(0, 1, 0), corner(1, 1, 0), u), v)
    val high = mix(mix(corner(0, 0, 1), corner(1, 0, 1), u), mix(corner(0, 1, 1), corner(1, 1, 1), u), v)
    return mix(low, high, w)
}
