"""Works out how the models of diamond cards move, and how their paints change.

Four things in the game make a model move:

- A recording. A texture holds where every point of the mesh is, for every few frames. This is what moves the figure.
  See read_recording.
- A timeline of about ten seconds. The first part is "idle", and usually comes again after its end. Then comes the
  "breakout", with something special. Its tracks have clips that change numbers of a material, or play an animation.
- An animation that a timeline plays, for things that have to follow the figure's hand and the like.
- An animation that a thing plays on its own, over and over.

The app only gets lists of moments with numbers. In between, the numbers go straight from one to the next.
"""

import bisect
import itertools
import math
import struct
import zlib

STEPS = 30  # for each second, how many moments to look at
STEEP = 1e8  # a slope that means a jump
# How much of each animated thing of Unity there is, by its number for it: its place, turn, size, and turn in degrees.
PLACE, TURN, SIZE, DEGREES = 1, 2, 3, 4
WIDTHS = {PLACE: 3, TURN: 4, SIZE: 3, DEGREES: 3}
TRANSFORM, THING = 4, 1  # Unity's numbers for what an animation can change
RENDERERS = {23, 137, 199}  # what paints a mesh, one with bones, and particles
HOLD = 1  # stays like it was at the end of a clip


def curve_at(keys, time):
    """The value of one of Unity's curves. Before its first and after its last point it stays as it is there."""
    if not keys:
        return 0
    if time <= keys[0]["time"]:
        return keys[0]["value"]
    for a, b in itertools.pairwise(keys):
        if time <= b["time"]:
            return between(a["time"], a["value"], a["outSlope"], b["time"], b["value"], b["inSlope"], time)
    return keys[-1]["value"]


def between(from_, value, slope, to, value2, slope2, time):
    """A point on the piece of a curve between two of its keys."""
    wide = to - from_
    if not wide or not all(abs(s) < STEEP for s in (slope, slope2)):
        return value2 if time >= to else value
    s = (time - from_) / wide
    return (
        (2 * s**3 - 3 * s**2 + 1) * value
        + (s**3 - 2 * s**2 + s) * wide * slope
        + (3 * s**2 - 2 * s**3) * value2
        + (s**3 - s**2) * wide * slope2
    )


def gradient_at(gradient, time):
    """The color of one of Unity's gradients, whose colors and alphas have keys of their own."""

    def on(keys, value):
        keys = sorted(keys, key=lambda k: k["time"])
        after = bisect.bisect([k["time"] for k in keys], time)
        if after in (0, len(keys)):
            return value(keys[min(after, len(keys) - 1)])
        a, b = keys[after - 1], keys[after]
        share = (time - a["time"]) / ((b["time"] - a["time"]) or 1)
        return [x + (y - x) * share for x, y in zip(value(a), value(b))]

    color = on(gradient["colorKeys"], lambda k: [k["color"][c] for c in "rgb"])
    return [*color, *on(gradient["alphaKeys"], lambda k: [k["alpha"]])]


def crc(text):
    """How an animation names things and numbers."""
    return zlib.crc32(text.encode())


class Animation:
    """One of Unity's animations. It changes numbers of a thing and of everything below that."""

    def __init__(self, tree):
        muscle = tree["m_MuscleClip"]
        self.begins, self.ends = muscle["m_StartTime"], muscle["m_StopTime"]
        self.repeats = bool(muscle["m_LoopTime"])
        clip = muscle["m_Clip"]
        clip = clip.get("data", clip)
        slots = []
        for bound in tree["m_ClipBindingConstant"]["genericBindings"]:
            count = WIDTHS.get(bound["attribute"], 1) if bound["typeID"] == TRANSFORM else 1
            slots += [(bound["path"], bound["typeID"], bound["attribute"], part) for part in range(count)]
        curves = [*_keyed(clip["m_StreamedClip"]), *_sampled(clip["m_DenseClip"])]
        curves += [lambda _, value=value: value for value in clip.get("m_ConstantClip", {}).get("data", [])]
        self._curves = {}
        for (path, kind, what, part), curve in zip(slots, curves):
            self._curves.setdefault((path, kind, what), {})[part] = curve

    def paths(self):
        return {path for path, *_ in self._curves}

    def moved(self):
        """(path, kind, what) for everything that this changes."""
        return list(self._curves)

    def at(self, path, kind, what, time):
        """The numbers of something at a time, or None if this doesn't change it."""
        found = self._curves.get((path, kind, what))
        return found and [found[part](time) for part in sorted(found)]

    def material(self, path, names, time):
        """{name: number, or {part: number}} for what this changes of a material. `names` has the ones it could be, each
        with whether it has several numbers."""
        out = {}
        for (where, kind, what), curves in self._curves.items():
            name, has_parts = names.get(what & 0x0FFFFFFF, (None, False))
            if name and where == path and kind in RENDERERS:
                value = curves[0](time)
                if has_parts:
                    out.setdefault(name, {})[what >> 28 & 3] = value
                else:
                    out[name] = value
        return out


def _keyed(streamed):
    """Curves that are kept as a list of moments, with the factors of the curve that starts there."""
    raw = struct.pack(f"<{len(streamed['data'])}I", *streamed["data"])
    keys, at = {}, 0
    while at < len(raw):
        time, count = struct.unpack_from("<fi", raw, at)
        at += 8
        for _ in range(count):
            which, *factors = struct.unpack_from("<i4f", raw, at)
            at += 20
            keys.setdefault(which, []).append((time, factors))

    def curve(which):
        own = keys.get(which) or [(0, (0, 0, 0, 0))]
        times = [time for time, _ in own]

        def at(time):
            start, (a, b, c, d) = own[max(bisect.bisect(times, time) - 1, 0)]
            x = max(time - start, 0) if math.isfinite(start) else 0
            return ((a * x + b) * x + c) * x + d

        return at

    return [curve(which) for which in range(streamed["curveCount"])]


def _sampled(dense):
    """Curves that are kept as a number for every so often."""
    count, rate, begins = dense["m_CurveCount"], dense["m_SampleRate"], dense["m_BeginTime"]

    def curve(which):
        values = dense["m_SampleArray"][which::count]

        def at(time):
            x = min(max((time - begins) * rate, 0), len(values) - 1)
            i = min(int(x), len(values) - 2) if len(values) > 1 else 0
            return values[i] + (values[min(i + 1, len(values) - 1)] - values[i]) * (x - i)

        return at

    return [curve(which) for which in range(count)]


class Clip:
    """A piece of a timeline's track."""

    def __init__(self, fields):
        self.begins, self.length = fields["m_Start"], fields["m_Duration"]
        self._speed, self._skips = fields["m_TimeScale"], fields["m_ClipIn"]
        self.holds = [fields.get(f"m_{when}ExtrapolationMode") == HOLD for when in ("Pre", "Post")]

    def has(self, time):
        return self.begins <= time < self.begins + self.length

    def share(self, time):
        return (time - self.begins) / self.length

    def inner(self, time):
        """The time inside of what this plays."""
        return (time - self.begins) * self._speed + self._skips


class Modifier:
    """Changes one number of a material while its clip lasts."""

    def __init__(self, clip, piece, fields):
        self.clip, self.piece, self.name, self._fields = clip, piece, fields["key"], fields
        self._kind = fields["entryType"]
        if self._kind == 4:  # Where the texture is, and not the texture itself
            self.name += "_ST"

    def at(self, time):
        """The number, or numbers, or None for a kind that no card needs."""
        share = self.clip.share(time)
        if self._kind == 1:
            own = self._fields["floatValue"]
            return curve_at(own["curve"]["m_Curve"], share) if own["type"] else own["value"]
        if self._kind == 0:
            own = self._fields["colorValue"]
            return gradient_at(own["gradient"], share) if own["type"] else [*own["value"].values()]
        if self._kind in (2, 4):
            own = self._fields["vectorValue" if self._kind == 2 else "texturePropertiesValue"]
            if own["type"]:
                return [curve_at(curve["m_Curve"], share) for curve in own["curve"]]
            return [*own["value"].values()]
        return None


class Timeline:
    """What happens in the seconds that a model moves. Everything is known by the number of the thing it happens to."""

    def __init__(self):
        self.idle, self.length = None, 0
        self.modifiers, self.animations, self.shows = {}, {}, {}
        self.placed = set()  # whose animations say where it is, and not how far it goes from there

    def add(self, script, name, thing, clips):
        """Adds a track: the class of its script, its name, what it is for, and [(clip, its fields, animation)]."""
        for clip, fields, animation in clips:
            self.length = max(self.length, clip.begins + clip.length)
            if script == "LooperTrack" and name.lower().startswith("idle"):
                self.idle = [clip.begins, clip.begins + clip.length]
            elif script == "MaterialModifierTrack":
                about = fields["template"]
                made = [Modifier(clip, about["m_materialIndex"], one) for one in about["m_modifiers"]["m_array"]]
                self.modifiers.setdefault(thing, []).extend(made)
            elif script == "AnimationTrack" and animation:
                self.animations.setdefault(thing, []).append((clip, animation))
            elif script == "ActivationTrack":
                self.shows.setdefault(thing, []).append([clip.begins, clip.begins + clip.length])

    def numbers(self, thing, piece, time):
        """The numbers of a material that are different now."""
        now = {}
        for modifier in self.modifiers.get(thing, ()):
            if modifier.piece == piece and modifier.name and modifier.clip.has(time):
                value = modifier.at(time)
                if value is not None:
                    now[modifier.name] = value
        return now

    def animation(self, thing, time):
        """(animation, the time in it) of what plays on a thing now, or None. Some hold on until the next one."""
        clips = self.animations.get(thing, ())
        for clip, animation in clips:
            if clip.has(time):
                return animation, clip.inner(time)
        before = max((c for c in clips if c[0].begins <= time), key=lambda c: c[0].begins, default=None)
        after = min((c for c in clips if c[0].begins > time), key=lambda c: c[0].begins, default=None)
        if before and before[0].holds[1]:
            return before[1], before[0].inner(before[0].begins + before[0].length)
        if after and after[0].holds[0]:
            return after[1], after[0].inner(after[0].begins)
        return None


def needed(points, tolerance):
    """Which of these moments matter. Each is [time, number, ...], and the others can be told from them."""
    keep = {0, len(points) - 1}
    todo = [(0, len(points) - 1)]
    while todo:
        first, last = todo.pop()
        a, b = points[first], points[last]
        worst, at = tolerance, None
        for i in range(first + 1, last):
            share = (points[i][0] - a[0]) / ((b[0] - a[0]) or 1)
            off = max(abs(x + (y - x) * share - z) for x, y, z in zip(a[1:], b[1:], points[i][1:]))
            if off > worst:
                worst, at = off, i
        if at is not None:
            keep.add(at)
            todo += [(first, at), (at, last)]
    return sorted(keep)


def moments(length):
    """The times to look at in so many seconds. The last one is just before the end."""
    count = max(round(length * STEPS), 1)
    return [*(i * length / count for i in range(count)), length - 1e-6]


def changes(times, rows, tolerance, matters=None):
    """What the numbers in `rows` do in these `times`: a plain list if they stay the same, and a list of moments with
    [time, number, ...] otherwise. If only something that follows from the numbers matters, that is in `matters`."""
    seen = matters or rows
    if all(abs(x - y) <= tolerance for row in seen for x, y in zip(row, seen[0])):
        return [*rows[0]]
    keep = needed([[time, *row] for time, row in zip(times, seen)], tolerance)
    return [[times[i], *rows[i]] for i in keep]


def read_recording(fields):
    """How a mesh's recording works, from the script on it. The recording is a texture. Its rows from the top have the
    first of the points' offsets, then one row is empty, and then come rows with the rest. Point after point, and frame
    after frame:

        x = red + green / 255, z = blue + alpha / 255      in the first rows
        y = red + green / 255, range = blue + alpha / 255  in the others

    All of them go from 0 to 1. The offset is (x - 0.5) * 0.02 * (range * 255 - 1), and the game's x goes the other way.

    The result has: how many points and frames, how many frames there are each second, and after how many it starts again.
    That is more than the last one, because it takes a moment to get from there to the first.
    """
    points, frames, length = fields["VertexCount"], fields["RecordedFrameCount"], fields["OriginalFrameCount"]
    step = max(round(length / frames), 1)  # only every so many frames were recorded
    rate = fields["OriginalFPS"] * fields["AnimationSpeed"] / step
    span = length / step
    return {"points": points, "frames": frames, "rate": rate, "span": span if span > frames - 1 else frames}
