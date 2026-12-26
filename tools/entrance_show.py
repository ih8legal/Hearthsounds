"""Finds out what happens when a minion comes into play with an entrance of its own.

An entrance is a prefab with a state machine, see playmaker.py. Most also have a timeline, see model_motion.py. They
move the minion and other things about, switch things on and off, start particles and sounds, and shake the camera. The
game's machines and timelines run while it is played. This runs through them once instead, and writes down what
happens when:

- Stage follows the machine and tells what each of its actions does.
- Show has the things of the prefab. It can say where each of them is at any time, and whether it can be seen.
- Actor is the minion.

Times are in seconds since the entrance began. Places are around the middle of the minion's place on the board: to the
right, up from the board, and away from us.
"""

import collections
import itertools
import math
import struct

from card_frames import NOWHERE, matrix, rounded
from card_frames import times as put_in
from diamond_models import Node, Scene, posed, unit
from diamond_models import turned as turned_by
from model_motion import (
    DEGREES,
    PLACE,
    RENDERERS,
    SIZE,
    THING,
    TRANSFORM,
    TURN,
    Clip,
    Timeline,
    crc,
    curve_at,
    moments,
)
from particles import gradient
from spell_effects import Cast, Heard, Reading, read_things, references

ACTOR, ORIGIN = "actor", "origin"
LONGEST = 9  # seconds
BUILT_IN = {10210: -1, 10209: -2}  # Unity's own meshes, by their place in the file that every game has
IDENTITY = [0, 0, 0, 1]
STAYS = ([0, 0, 0], IDENTITY, [1, 1, 1])
# Where the middle of the board is in the game's world. Things that cover all of it are put there.
CENTER = [-7.79, -0.05, -5.46]
# How bright the game's boards are. Each has its own color, but they are all close to this one.
AMBIENT = {"r": 0.87, "g": 0.84, "b": 0.82, "a": 1}


def last(events, time, usual=None):
    """What the last of some events before a time says. Each is (time, what)."""
    found = usual
    for at, what in events:
        if at > time + 1e-6:
            break
        found = what
    return found


def ease(kind, x):
    """How far something is that goes from 0 to 1, by the number that PlayMaker and iTween have for the way it does."""
    x = min(max(x, 0), 1)
    powers = {0: 2, 3: 3, 6: 4, 9: 5}
    base, way = kind // 3 * 3, kind % 3
    if kind > 20:
        return x
    if base in powers:
        begins = lambda t: t ** powers[base]  # noqa: E731
    elif base == 12:
        begins = lambda t: 1 - math.cos(t * math.pi / 2)  # noqa: E731
    elif base == 15:
        begins = lambda t: 2 ** (10 * (t - 1)) if t > 0 else 0  # noqa: E731
    else:
        begins = lambda t: 1 - math.sqrt(max(1 - t * t, 0))  # noqa: E731
    if way == 0:
        return begins(x)
    if way == 1:
        return 1 - begins(1 - x)
    return begins(2 * x) / 2 if x < 0.5 else 1 - begins(2 - 2 * x) / 2


def inverse(m):
    """The matrix that undoes another one."""
    (a, b, c, x), (d, e, f, y), (g, h, i, z) = m[0:4], m[4:8], m[8:12]
    whole = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(whole) < 1e-9:
        return NOWHERE
    rows = [
        [(e * i - f * h) / whole, (c * h - b * i) / whole, (b * f - c * e) / whole],
        [(f * g - d * i) / whole, (a * i - c * g) / whole, (c * d - a * f) / whole],
        [(d * h - e * g) / whole, (b * g - a * h) / whole, (a * e - b * d) / whole],
    ]
    return [n for row in rows for n in (*row, -sum(r * p for r, p in zip(row, (x, y, z))))]


def turned(turn):
    """A turn as a quaternion. It can be one already, or three angles."""
    return turn if len(turn) == 4 else turned_by([angle or 0 for angle in turn])


def taken_apart(m):
    """The place, turn and size that a matrix is made of. The turn is a quaternion."""
    size = [math.hypot(*m[column:11:4]) for column in range(3)]
    rows = [[m[row * 4 + column] / (size[column] or 1) for column in range(3)] for row in range(3)]
    (a, b, c), (d, e, f), (g, h, i) = rows
    if a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g) < 0:  # It is mirrored.
        size[0] *= -1
        a, d, g = -a, -d, -g
    # Each of these four is one of the quaternion's numbers, times two. The largest one gives the other three.
    ways = [
        (1 + a - e - i, lambda n: [n / 2, (b + d) / n / 2, (c + g) / n / 2, (h - f) / n / 2]),
        (1 - a + e - i, lambda n: [(b + d) / n / 2, n / 2, (f + h) / n / 2, (c - g) / n / 2]),
        (1 - a - e + i, lambda n: [(c + g) / n / 2, (f + h) / n / 2, n / 2, (d - b) / n / 2]),
        (1 + a + e + i, lambda n: [(h - f) / n / 2, (c - g) / n / 2, (d - b) / n / 2, n / 2]),
    ]
    square, quaternion = max(ways, key=lambda way: way[0])
    return m[3::4], quaternion(math.sqrt(square)), size


def is_close(a, b):
    return all(abs(x - y) < 0.02 for x, y in zip(a, b))


MATERIAL = 21  # what the oldest animations say instead of what paints a thing
PARTS = {letter: part for letters in ("rgba", "xyzw") for part, letter in enumerate(letters)}
PLACED = "scale.x", "scale.y", "offset.x", "offset.y"  # what they call where a texture is


class OldAnimation:
    """One of Unity's older animations. It can be asked the same as model_motion.Animation."""

    def __init__(self, tree):
        self._numbers, self._materials, ends = collections.defaultdict(dict), collections.defaultdict(dict), [0]

        def keys(curve):
            found = sorted(curve["m_Curve"], key=lambda key: key["time"])
            ends.append(found[-1]["time"] if found else 0)
            return found

        groups = {PLACE: "m_PositionCurves", SIZE: "m_ScaleCurves", TURN: "m_RotationCurves", DEGREES: "m_EulerCurves"}
        for what, field in groups.items():
            for one in tree.get(field) or []:
                found = keys(one["curve"])
                for part, axis in enumerate("xyzw" if what == TURN else "xyz"):
                    own = [key | {f: key[f][axis] for f in ("value", "inSlope", "outSlope")} for key in found]
                    self._numbers[crc(one["path"]), TRANSFORM, what][part] = own
        for one in tree.get("m_FloatCurves") or []:
            path, name, found = crc(one["path"]), one["attribute"], keys(one["curve"])
            if name.startswith("material.") or one["classID"] == MATERIAL:
                name, _, part = name.removeprefix("material.").partition(".")
                name, part = (name + "_ST", PLACED.index(part)) if part in PLACED else (name, PARTS.get(part, -1))
                self._materials[path][name, part] = found
            else:
                self._numbers[path, one["classID"], crc(name)][0] = found
        self.begins, self.ends = 0, max(ends)
        self.repeats = tree.get("m_WrapMode") == 2

    def moved(self):
        return list(self._numbers)

    def at(self, path, kind, what, time):
        found = self._numbers.get((path, kind, what))
        return found and [curve_at(found[part], time) for part in sorted(found)]

    def material(self, path, names, time):
        known = {name: parts for name, parts in names.values()}
        out = {}
        for (name, part), found in self._materials.get(path, {}).items():
            if known.get(name) and part >= 0:
                out.setdefault(name, {})[part] = curve_at(found, time)
            elif name in known:
                out[name] = curve_at(found, time)
        return out


class Change:
    """Changes a number of a material from some time on. After `until` it stays as it is."""

    def __init__(self, begins, piece, name, value):
        self.clip = Clip({"m_Start": begins, "m_Duration": math.inf, "m_TimeScale": 1, "m_ClipIn": 0})
        self.piece, self.name, self.until, self._value = piece, name, math.inf, value

    def at(self, time):
        return self._value(min(time, self.until))


class Stage(Cast):
    """Follows the machine of an entrance, and tells the show what it does."""

    def __init__(self, show, things, beside):
        super().__init__(things, beside)
        self.show, self.known, self.values, self.changes = show, {}, collections.defaultdict(list), []
        self.finished, self.voice = None, 0
        self.unknown = collections.Counter()

    # What a machine knows

    def thing(self, given):
        """The number of the thing that an action is for, or ACTOR or ORIGIN."""
        if isinstance(given, dict):
            name = given.get("variable")
            if name in self.known:
                return self.known[name]
            given = self.machine["variables"].get(name)
        if isinstance(given, tuple):
            return self.show.by_place(given[1]) if not given[0] else None
        return self.show.by_place(given) if isinstance(given, int) and not isinstance(given, bool) else None

    def value(self, given, usual=0):
        """What a parameter is as time goes by."""
        if isinstance(given, dict) and "variable" in given:
            name = given["variable"]
            first = self.machine["variables"].get(name)
            first = usual if first is None or isinstance(first, tuple) else first
            return lambda time: (last(self.values[name], time) or (lambda _: first))(time)
        return lambda _, given=usual if given is None else given: given

    def now(self, given, time, usual=0):
        return self.value(given, usual)(time)

    # What happens

    def run(self, key, event, at):
        self.machine = self.things[key][1]["machine"] or {"variables": {}}
        return super().run(key, event, at)

    def ends(self, key, does, variables):
        out = super().ends(key, does, variables)
        for name, given in does:
            event, waits = None, 0
            if name == "SpellPlayerSideEventAction":
                event = given.get("m_FriendlyEvent")
            elif name == "ActorPremiumEventAction":
                event = given.get("m_NormalEvent")
            elif name == "PlatformEventAction":
                event = given.get("m_DefaultEvent")
            elif name == "SendEventBasedOnEntityTagAction":
                usual = [r["m_event"] for r in given.get("m_rangeEventArray") or [] if not r["m_range"]["m_minValue"]]
                event = usual[0] if usual else None
            elif name.startswith("SendEvent") and given.get("sendEvent"):
                event, waits = given["sendEvent"], self.now(given.get("delay"), 0) or 0
            elif name == "IntCompare":
                event = given.get("greaterThan")
            elif name == "FloatCompare":
                event = given.get("equal")
            if isinstance(event, str) and event:
                out.append((waits, event, True))
        return out

    def lasts(self, key, name, given, variables):
        if name in ("AnimationPlaythroughAction", "AnimatorPlaythroughAction", "PlayAnimation", "AnimationPlayAction"):
            animation = self.animation(name, given)
            if animation:
                return (None if animation.repeats else animation.ends - animation.begins), True
        return super().lasts(key, name, given, variables)

    def animation(self, name, given):
        """What an action plays on its thing."""
        thing = self.thing(given.get("gameObject") or given.get("m_GameObject"))
        if thing is None or thing == ORIGIN:
            return None
        if name.startswith("Animator"):
            state = given.get("m_StateName") or given.get("stateName")
            return self.show.state(thing, state) if isinstance(thing, int) else None
        return self.show.old_animation(thing, self.now(given.get("m_AnimName") or given.get("animName"), 0, ""))

    def hear(self, key, name, given, variables, now):
        super().hear(key, name, given, variables, now)
        act = getattr(self, f"do_{name}", None)
        if act:
            act(given, now)
        elif "Audio" not in name:
            self.unknown[name] += 1

    def entered(self, now):
        """Numbers that a state changes stay as they are when the next one begins."""
        for change in self.changes:
            change.until = min(change.until, now)
        self.changes = []

    # Who is who

    def do_SpellInitActorVariables(self, given, now):
        for field in ("m_actorObject", "m_rootObject", "m_rootObjectMesh"):
            if isinstance(given.get(field), dict):
                self.known[given[field].get("variable")] = ACTOR

    def do_SpellGetActorAction(self, given, now):
        if isinstance(given.get("m_GameObject"), dict):
            self.known[given["m_GameObject"].get("variable")] = ACTOR

    def do_GetParent(self, given, now):
        if isinstance(given.get("storeResult"), dict):
            thing = self.thing(given.get("gameObject"))
            above = self.show.nodes[thing].above if isinstance(thing, int) else ORIGIN
            self.known[given["storeResult"]["variable"]] = above

    def do_GetPosition(self, given, now):
        if isinstance(given.get("vector"), dict) and "variable" in given["vector"]:
            thing = self.thing(given.get("gameObject"))
            if thing is not None:
                found = self.show.matrix(thing, now)
                place = {"x": found[3] + CENTER[0], "y": found[7] + CENTER[1], "z": found[11] + CENTER[2]}
                self.values[given["vector"]["variable"]].append((now, lambda _: place))

    def do_SpellGetLocationAction(self, given, now):
        if isinstance(given.get("m_StorePosition"), dict):
            middle = dict(zip("xyz", CENTER))
            self.values[given["m_StorePosition"].get("variable")].append((now, lambda _: middle))

    # The minion

    def do_InitializeCustomSpawn(self, given, now):
        for field, what in (("actorOutput", ACTOR), ("actorParentOutput", ORIGIN)):
            if isinstance(given.get(field), dict):
                self.known[given[field].get("variable")] = what
        above = self.thing(given.get("tokenRoot"))
        if above is not None:
            self.show.hang(
                now, ACTOR, above, *(given.get(f"resetActor{what}") for what in ("Position", "Rotation", "Scale"))
            )

    def do_FinalizeCustomSpawn(self, given, now):
        self.show.hang(now, ACTOR, ORIGIN, True, True, True)
        self.show.actor.rests = now

    def do_ActorSetVisibilityRecursiveAction(self, given, now):
        self._show(given.get("m_GameObject"), given.get("m_Visible"), True, now)

    def do_ActorSetVisibility(self, given, now):
        self._show(given.get("m_ActorObject"), given.get("m_Visible"), True, now)

    def _show(self, given, visible, below, now):
        thing = self.thing(given)
        visible = bool(self.now(visible, now))
        if thing == ACTOR:
            self.show.actor.seen.append((now, visible))
        elif isinstance(thing, int):
            for i in self.show.below(thing) if below else [thing]:
                self.show.visible[i].append((now, visible))

    # Other things

    def do_SetVisibilityRecursiveAction(self, given, now):
        self._show(
            given.get("gameObject"), given.get("visible"), self.now(given.get("includeChildren"), now, True), now
        )

    def do_SetVisibilityRecursiveDelayAction(self, given, now):
        self.do_SetVisibilityRecursiveAction(given, now + (self.now(given.get("m_Delay"), now) or 0))

    def do_SetVisibility(self, given, now):
        self._show(given.get("gameObject"), given.get("visible"), False, now)

    def do_ActivateGameObject(self, given, now):
        thing = self.thing(given.get("gameObject"))
        if isinstance(thing, int):
            on = bool(self.now(given.get("activate"), now))
            for i in self.show.below(thing) if self.now(given.get("recursive"), now) else [thing]:
                self.show.active[i].append((now, on))

    def do_DestroyObject(self, given, now):
        thing = self.thing(given.get("gameObject"))
        if isinstance(thing, int):
            self.show.active[thing].append((now + (self.now(given.get("delay"), now) or 0), False))

    def do_ParticlePlayAction(self, given, now):
        self._particles(given, now, True)

    def do_ParticleStopAction(self, given, now):
        self._particles(given, now, False)

    def _particles(self, given, now, plays):
        thing = self.thing(given.get("m_GameObject"))
        if isinstance(thing, int):
            for i in self.show.below(thing) if self.now(given.get("m_IncludeChildren"), now) else [thing]:
                self.show.emits[i].append((now, plays))

    def do_SetParent(self, given, now):
        thing, above = self.thing(given.get("gameObject")), self.thing(given.get("parent"))
        above = ORIGIN if above is None else above
        kept = [self.now(given.get(f"resetLocal{what}"), now, False) for what in ("Position", "Rotation", "Scale")]
        stays = bool(self.now(given.get("worldPositionStays"), now, True))
        if thing is None or thing in self.show.chain(above, now):
            return  # Nothing can be a part of its own parts.
        if thing == ACTOR or isinstance(thing, int):
            self.show.hang(now, thing, above, *kept, stays=stays)

    def _vector(self, given, now, axes=("x", "y", "z")):
        """[x, y, z] with None for what stays as it is."""
        out = [None] * 3
        vector = given.get("vector")
        if vector is not None and not (isinstance(vector, dict) and vector.get("variable") == ""):
            value = self.now(vector, now, None)
            if isinstance(value, dict) and "x" in value:
                out = [value[axis] for axis in "xyz"]
        for i, axis in enumerate(axes):
            own = given.get(axis)
            if own is not None and not (isinstance(own, dict) and own.get("variable") == ""):
                value = self.now(own, now, None)
                out[i] = value if isinstance(value, (int, float)) else out[i]
        return out

    def do_SetPosition(self, given, now):
        self.show.pose(
            now, self.thing(given.get("gameObject")), "place", self._vector(given, now), given.get("space") == 0
        )

    def do_SetRotation(self, given, now):
        angles = self._vector(given, now, ("xAngle", "yAngle", "zAngle"))
        self.show.pose(now, self.thing(given.get("gameObject")), "turn", angles, given.get("space") == 0)

    def do_SetScale(self, given, now):
        self.show.pose(now, self.thing(given.get("gameObject")), "size", self._vector(given, now))

    def _tween(self, given, now, what, field, back=False):
        thing = self.thing(given.get("gameObject"))
        aim = self.now(given.get(field), now, None)
        if thing is None or thing == ORIGIN or not isinstance(aim, dict) or "x" not in aim:
            return
        begins, lasts = now + (self.now(given.get("delay"), now) or 0), self.now(given.get("time"), now, 1) or 0
        aim = [aim[axis] for axis in "xyz"]
        if what == "place" and given.get("space") == 0:
            aim = self.show.inside(thing, aim, now)
        self.show.tween(begins, lasts, thing, what, aim, given.get("easeType") or 0, back)

    def do_iTweenMoveTo(self, given, now):
        self._tween(given, now, "place", "vectorPosition")

    def do_iTweenScaleTo(self, given, now):
        self._tween(given, now, "size", "vectorScale")

    def do_iTweenScaleFrom(self, given, now):
        self._tween(given, now, "size", "vectorScale", back=True)

    # Animations

    def do_TimelinePlay(self, given, now):
        thing = self.thing(given.get("gameObject"))
        if isinstance(thing, int):
            self.show.start_timeline(thing, now)

    def do_SetTimelineEnabled(self, given, now):
        if self.now(given.get("enableTimeline"), now, True):
            self.do_TimelinePlay(given, now)

    def do_EnableBehaviour(self, given, now):
        """An animator that is switched on starts with what it does first."""
        thing = self.thing(given.get("component"))
        if isinstance(thing, int) and self.now(given.get("enable"), now) and self._is_animator(given.get("component")):
            self.show.start_animator(thing, now)

    def do_SetProperty(self, given, now):
        what = given.get("targetProperty") or {}
        if what.get("PropertyName") == "enabled" and what.get("BoolParameter"):
            self.do_EnableBehaviour({"component": what.get("TargetObject"), "enable": True}, now)

    def _is_animator(self, given):
        return isinstance(given, tuple) and not given[0] and self.show.kind(given[1]) == "Animator"

    def do_SetAnimatorTrigger(self, given, now):
        thing, name = self.thing(given.get("gameObject")), self.now(given.get("trigger"), now, "")
        if isinstance(thing, int):
            animation = self.show.triggered(thing, name)
            if animation:
                self.show.start(now, thing, animation)

    def _animate(self, name, given, now):
        thing, animation = self.thing(given.get("gameObject") or given.get("m_GameObject")), self.animation(name, given)
        if animation:
            self.show.start(now, thing, animation)

    def do_AnimatorPlayAction(self, given, now):
        self._animate("Animator", given, now)

    do_AnimatorPlaythroughAction = do_AnimatorPlay = do_AnimatorPlayAction

    def do_PlayAnimation(self, given, now):
        self._animate("Animation", given, now)

    do_AnimationPlaythroughAction = do_AnimationPlayAction = do_PlayAnimation

    def do_AddAnimationClip(self, given, now):
        thing, clip = self.thing(given.get("gameObject")), given.get("animationClip")
        if thing is not None and isinstance(clip, tuple):
            self.show.add_animation(thing, self.now(given.get("animationName"), now, ""), clip)

    # Numbers that change

    def _set(self, field, now, value):
        """Lets a variable be something from now on. `value` gets the seconds since then."""
        if isinstance(field, dict) and field.get("variable"):
            self.values[field["variable"]].append((now, lambda time: value(time - now)))

    def do_AnimateFloat(self, given, now):
        curve = given.get("animCurve") or {}
        lasts = self.now(given.get("time"), now) if isinstance(given.get("time"), (int, float)) else 0
        speed = curve.get("lasts", 0) / lasts if lasts else 1
        self._set(given.get("floatVariable"), now, lambda t: curve_at(curve.get("keys") or [], t * speed))

    do_AnimateFloatV2 = do_AnimateFloat

    def _eased(self, given, now, field):
        first, end = (self.now(given.get(name), now) for name in ("fromValue", "toValue"))
        lasts, waits = self.now(given.get("time"), now) or 0, self.now(given.get("delay"), now) or 0
        kind = given.get("easeType") or 0

        def value(t):
            share = ease(kind, (t - waits) / lasts) if lasts else 1
            if isinstance(first, dict) and isinstance(end, dict):
                return {key: first[key] + (end[key] - first[key]) * share for key in first}
            return first + (end - first) * share

        if isinstance(first, dict) == isinstance(end, dict):
            self._set(given.get(field), now, value)

    def do_EaseFloat(self, given, now):
        self._eased(given, now, "floatVariable")

    def do_EaseColor(self, given, now):
        self._eased(given, now, "colorVariable")

    def do_ColorInterpolate(self, given, now, colors=None):
        colors = colors or [self.now(color, now) for color in given.get("colors") or []]
        lasts = self.now(given.get("time"), now) or 0
        if not colors or not all(isinstance(color, dict) for color in colors):
            return

        def value(t):
            x = min(max(t / lasts if lasts else 1, 0), 1) * (len(colors) - 1)
            a, b = colors[int(x)], colors[min(int(x) + 1, len(colors) - 1)]
            return {key: a[key] + (b[key] - a[key]) * (x - int(x)) for key in a}

        self._set(given.get("storeColor"), now, value)

    def do_TwoColorInterpolateAction(self, given, now):
        self.do_ColorInterpolate(given, now, [self.now(given.get(name), now) for name in ("color1", "color2")])

    def _change(self, given, now, name, value, things=None):
        for thing in things or [self.thing(given.get("gameObject"))]:
            if isinstance(thing, int) and name:
                change = Change(now, self.now(given.get("materialIndex"), now) or 0, name, value)
                self.show.timeline.modifiers.setdefault(thing, []).append(change)
                if given.get("everyFrame"):
                    self.changes.append(change)
                else:
                    change.until = now

    def do_SetMaterialColor(self, given, now):
        color = self.value(given.get("color"), {})
        name = self.now(given.get("namedColor"), now, "") or "_Color"
        self._change(given, now, name, lambda time: [color(time).get(c, 1) for c in "rgba"])

    def do_SetMaterialFloat(self, given, now):
        self._change(given, now, self.now(given.get("namedFloat"), now, ""), self.value(given.get("floatValue")))

    do_SetMaterialFloatAction = do_SetMaterialFloat

    def do_SetMaterialFloatMultiAction(self, given, now):
        things = [self.thing(one) for one in given.get("gameObjectList") or []]
        self._change(
            given, now, self.now(given.get("namedFloat"), now, ""), self.value(given.get("floatValue")), things
        )

    # The camera, the board and the end

    def do_GetBoardAmbientColorAction(self, given, now):
        self._set(given.get("m_Color"), now, lambda _: AMBIENT)

    do_GetAmbientColorAction = do_GetBoardAmbientColorAction

    def do_SetAmbientColorAction(self, given, now):
        """This makes the whole board darker, or gives it another color."""
        change = Change(now, None, None, self.value(given.get("m_Color"), AMBIENT))
        self.show.ambient.append(change)
        if given.get("m_EveryFrame"):
            self.changes.append(change)
        else:
            change.until = now

    def do_MainCameraShakerAction(self, given, now):
        amount = self.now(given.get("m_Amount"), now, {})
        lasts, waits = self.now(given.get("m_Time"), now) or 0, self.now(given.get("m_Delay"), now) or 0
        self.show.shake(now + waits, lasts, amount, lambda share: 1 - share)

    def do_CameraShakerAction(self, given, now):
        curve = given.get("m_IntensityCurve") or {}
        keys, lasts = curve.get("keys") or [], curve.get("lasts", 0)
        waits = self.now(given.get("m_Delay"), now) or 0
        self.show.shake(
            now + waits, lasts, self.now(given.get("m_Amount"), now, {}), lambda x: curve_at(keys, x * lasts)
        )

    def do_SpellFinishAction(self, given, now):
        if self.finished is None:
            self.finished = now + (self.now(given.get("m_Delay"), now) or 0)

    def do_ActivatePlaySoundSpellsAction(self, given, now):
        self.voice = now

    def play_sound(self, place, at):
        """A sound that is started by the timeline."""
        sound = self.show.sounds[place]
        volume = min(sound.get("loud", 1) * sound.get("volume", 1), 1)
        if sound["clips"] and volume:
            self.heard.append(Heard(round(at, 3), sound["clips"], round(volume, 3), (self.show.file, place)))


class Actor:
    """The minion itself. The app shows a whole card in its place."""

    def __init__(self, show):
        self.show = show
        self.seen = []  # (when, whether it can be seen)
        self.held = [(-math.inf, ORIGIN)]  # (when, what moves it)
        self.poses = collections.defaultdict(list, {"place": [], "turn": [], "size": []})
        self.playing = []  # (when, animation)
        self.names = {}  # animations that were added to it
        self.rests = None  # when it is in its place, and nothing moves it any longer

    def shows(self, time):
        """Whether it can be seen. If the first thing that happens to it is that it appears, it wasn't there before."""
        if self.rests is not None and time >= self.rests:
            return True
        above = last(self.held, time)
        there = last(self.seen, time, not (self.seen and self.seen[0][1]))
        return there and (above == ORIGIN or self.show.shows(above, time))

    def at(self, time, still=False):
        """Its matrix. If it is `still`, no animation has begun yet."""
        if self.rests is not None and time >= self.rests:
            return NOWHERE
        place, turn, size = self.show.posed(self.poses, time, STAYS)
        found = last([(at, (at, one)) for at, one in self.playing], time)
        if found and not still and not self._is_over(*found, time):
            begins, animation = found
            inside = inside_of(animation, time - begins)
            paths = [path for path, kind, _ in animation.moved() if kind == TRANSFORM]
            # The minion's own parts have names that the prefab doesn't know. The first one is the one that matters.
            path = crc("") if crc("") in paths else paths[0] if paths else None
            if path is not None:
                moved = posed(animation, path, inside)
                place, turn, size = (x or y for x, y in zip(moved, (place, turn, size)))
        return put_in(self.show.matrix(last(self.held, time), time, still), matrix(place, unit(turn), size))

    def _is_over(self, begins, animation, time):
        """Whether an animation has ended, and something else has moved it since then."""
        ends = math.inf if animation.repeats else begins + animation.ends - animation.begins
        return time >= ends and any(ends - 0.01 <= at <= time for events in self.poses.values() for at, _ in events)


def inside_of(animation, time):
    """The time in an animation that has been playing for so many seconds."""
    lasts = (animation.ends - animation.begins) or 1
    return animation.begins + (time % lasts if animation.repeats else min(max(time, 0), lasts))


# What matters of an entrance's prefab, apart from what a model has too
READ = {
    "ParticleSystem",
    "ParticleSystemRenderer",
    "PlayableDirector",
    "Animation",
    "SkinnedMeshRenderer",
    "MeshFilter",
}


# Where a script's component says if it is on, and then which script it is. Before that comes the thing it belongs to.
ENABLED = 12

# A script that takes a picture of some things all the time, and shows it on another one. The app can't do that.
FILMS = "RenderToTexture"


class Thing(Node):
    """A thing of an entrance's prefab. Unlike the ones of a model, it can have particles and older animations."""

    def __init__(self, *about):
        super().__init__(*about)
        self.system = self.face = None
        self.old, self.starts_with = [], None
        self.fudge = 0


class Show(Scene):
    """An entrance: a prefab, and what its machine and its timeline do with it."""

    def __init__(self, parts, thing):
        self.parts, self.file = parts, thing[0]
        self.nodes, self._by_place = [], {}
        self.timeline, self.actor, self.odd = Timeline(), Actor(self), collections.Counter()
        self.films = []  # the things that take pictures of others
        self._walk(thing[1], None, "")

        def events():
            return collections.defaultdict(list)

        # {thing: [(when, what), ...]}
        self.active, self.visible, self.emits, self.hung, self.started = (events() for _ in range(5))
        self.poses = collections.defaultdict(events)
        self.controlled = events()  # {thing: [[from, to], ...]} for what a timeline switches on
        self.names = {}  # {thing: {name: an animation that was added to it}}
        self.shakes, self.shades, self.ambient = [], [], []
        self._begun, self._clips = set(), {}
        self._known, self._woken, self._settled = {}, {}, False
        effect = Reading(parts.file(thing[0])).effect(thing[1])
        self.sounds = effect["sounds"]
        self.stage = Stage(self, self._heard_there(thing, effect), parts.beside)
        waiting = []
        for i, node in enumerate(self.nodes):
            if node.director and node.director["m_Enabled"] and node.director.get("m_InitialState") == 1:
                if self._is_on(node):
                    self.start_timeline(i, 0)
                else:
                    waiting.append(i)
            first = self.state(i, None) if node.animates else self.old_animation(i, "") if node.starts_with else None
            if first:
                self.started[i].append((-math.inf, first))
        self.stage.play(thing, 0)
        for i in waiting:  # These start when they are switched on.
            for wakes in self.wakes(i)[:1]:
                self.start_timeline(i, wakes)
        self._settled = True
        self.lands = self.actor.rests = self._landing()

    def _heard_there(self, thing, effect):
        """The effect itself, and everything that it can play."""
        things = {thing: ("effect", effect)}
        states = (effect["machine"] or {"states": {}})["states"].values()
        asked = [r for state in states for name, given in state["does"] if "Audio" in name for r in references(given)]
        for inner, place in asked:
            name = self.parts.beside(thing[0], inner) if inner else thing[0]
            if name and (name, place) not in things:
                found = read_things(self.parts.file(name), {place}).get(place)
                things |= {(name, place): found} if found else {}
        return things

    # Reading the prefab

    def _node(self, *about):
        return Thing(*about)

    def _component(self, node, kind, place):
        if kind == "MonoBehaviour" and self._script(place) == FILMS:
            self.films.append(self.nodes.index(node))
        if kind not in READ:
            return
        tree = self.parts.file(self.file).tree(place)
        if kind == "PlayableDirector":
            node.director = tree  # The machine can switch it on later.
        elif kind == "ParticleSystem":
            node.system = tree
        elif kind == "ParticleSystemRenderer":
            node.face, node.drawn, node.order = tree, bool(tree["m_Enabled"]), tree["m_SortingOrder"]
            node.materials = [self.parts.follow(self.file, m) for m in tree["m_Materials"]]
            node.fudge = tree["m_SortingFudge"]
            if tree["m_RenderMode"] == 4:
                node.mesh = self.mesh(tree["m_Mesh"])
        elif kind == "Animation":
            node.old = [ref for ref in (tree["m_Animation"], *tree["m_Animations"]) if ref["m_PathID"]]
            node.starts_with = bool(
                tree["m_PlayAutomatically"] and tree["m_Enabled"] and tree["m_Animation"]["m_PathID"]
            )
        elif kind == "SkinnedMeshRenderer":
            node.bones = tree["m_Bones"]
        elif not node.mesh:
            node.mesh = self.mesh(tree["m_Mesh"])

    def _script(self, place):
        """The name of a component's script if it is on. There are large ones, so this doesn't read the rest of it."""
        raw, _ = self.parts.file(self.file).raw(place)
        is_on, *reference = struct.unpack_from("<iiq", raw, ENABLED)
        about = is_on and self.parts.follow(self.file, dict(zip(("m_FileID", "m_PathID"), reference)))
        return self.parts.tree(about)["m_ClassName"] if about else None

    def mesh(self, reference):
        """A mesh, or the number of one of Unity's own."""
        return (
            self.parts.follow(self.file, reference) if self._is_ours(reference) else BUILT_IN.get(reference["m_PathID"])
        )

    def _is_ours(self, reference):
        return reference["m_PathID"] not in BUILT_IN or not reference["m_FileID"]

    def by_place(self, place):
        return self._by_place.get(place)

    def kind(self, place):
        return self.parts.file(self.file).kind(place)

    def below(self, i):
        """A thing and everything below it."""
        out = {i}
        for j in range(i + 1, len(self.nodes)):
            if self.nodes[j].above in out:
                out.add(j)
        return sorted(out)

    def _up(self, i):
        """A thing and everything above it."""
        while i is not None:
            yield i
            i = self.nodes[i].above

    def state(self, i, name):
        return self._animation(i, name)

    def triggered(self, i, trigger):
        """What an animator goes on with after a trigger. The way there starts at its first state, or at any."""
        controller = self.nodes[i].controller
        tree = self.parts.tree(controller) if controller else {}
        for machine in ((tree.get("m_Controller") or {}).get("m_StateMachineArray") or [])[:1]:
            states, first = machine["data"]["m_StateConstantArray"], machine["data"]["m_DefaultState"]
            ways = states[first]["data"]["m_TransitionConstantArray"] if first < len(states) else []
            for way in [*ways, *machine["data"].get("m_AnyStateTransitionConstantArray", [])]:
                asked = [one["data"]["m_EventID"] for one in way["data"]["m_ConditionConstantArray"]]
                if crc(trigger) in asked and way["data"]["m_DestinationState"] < len(states):
                    return self._animation(i, number=way["data"]["m_DestinationState"])
        return None

    def start_animator(self, i, now):
        first = self.state(i, None)
        if first:
            self.start(now, i, first)

    def old_animation(self, thing, name):
        """The older animation with a name that is on a thing. Without a name, it is its first."""
        added = self.actor.names if thing == ACTOR else self.names.get(thing, {})
        if name in added:
            return added[name]
        for reference in self.nodes[thing].old if isinstance(thing, int) else ():
            found = self._old(self.parts.follow(self.file, reference))
            if found and (not name or found[0] == name):
                return found[1]
        return None

    def _old(self, thing):
        if thing not in self._clips:
            tree = self.parts.tree(thing) if thing else None
            self._clips[thing] = tree and (tree["m_Name"], OldAnimation(tree))
        return self._clips[thing]

    def add_animation(self, thing, name, clip):
        inner, place = clip
        file = self.parts.beside(self.file, inner) if inner else self.file
        found = self._old((file, place)) if file else None
        if found:
            (self.actor.names if thing == ACTOR else self.names.setdefault(thing, {}))[name] = found[1]

    def _landing(self):
        """When the minion is in its place for good. Once an entrance is over the game takes the minion out of it. So it
        doesn't matter where its animations would leave it."""
        times = moments(LONGEST)
        told = max((t for t in (self.actor.rests, self.stage.finished) if t is not None), default=None)
        self.actor.rests = None
        there = [is_close(self.actor.at(time), NOWHERE) for time in times]
        if told is None:
            told = next((times[i + 1] for i in range(len(times) - 2, -1, -1) if not there[i]), 0)
        rests = next((t for i, t in enumerate(times) if t >= told - 0.001 and all(there[i : i + 4])), told)
        seen = next((time for time in times if self.actor.shows(time)), 0)
        return max(told, rests, seen)

    # What happens

    def start(self, now, thing, animation):
        (self.actor.playing if thing == ACTOR else self.started[thing]).append((now, animation))

    def _poses(self, thing):
        return self.actor.poses if thing == ACTOR else self.poses[thing]

    def pose(self, now, thing, what, values, in_world=False):
        """Puts, turns or sizes a thing. The ones of the three values that are None stay as they are."""
        if thing is None or thing == ORIGIN or all(value is None for value in values):
            return
        if what == "place" and in_world:
            values = self.inside(thing, values, now)
        elif what != "turn":
            usual = STAYS if thing == ACTOR else self.nodes[thing].at
            before = self.posed(self._poses(thing), now, usual)[0 if what == "place" else 2]
            values = [b if v is None else v for v, b in zip(values, before)]
        self._poses(thing)[what].append((now, values))

    def inside(self, thing, place, now):
        """A place in the game's world as one inside of what moves a thing."""
        above = self._above(thing, now)
        before = self.matrix(thing, now)[3::4]
        place = [b if v is None else v - c for v, c, b in zip(place, CENTER, before)]
        back = inverse(self.matrix(above, now))
        return [sum(r * p for r, p in zip(back[k : k + 3], place)) + back[k + 3] for k in (0, 4, 8)]

    def tween(self, begins, lasts, thing, what, aim, kind, back):
        """Moves or sizes a thing bit by bit, to an aim or back from it."""
        self._poses(thing)[f"{what} tween"].append((begins, (lasts, aim, kind, back)))

    def hang(self, now, thing, above, place, turn, size, stays=True):
        """Lets something else move a thing, or the minion. It `stays` where it is in the world for now, or else where it is
        inside of what moves it. But some of that can be reset."""
        still = now <= 0  # A machine takes its first steps before any animation does.
        own = (
            taken_apart(put_in(inverse(self.matrix(above, now, still)), self.matrix(thing, now, still)))
            if stays
            else [None] * 3
        )
        if thing == ACTOR:
            self.actor.held.append((now, above))
        else:
            self.hung[thing].append((now, (above, stays)))
        for what, resets, value, usual in zip(("place", "turn", "size"), (place, turn, size), own, STAYS):
            if resets or stays:
                self._poses(thing)[what].append((now, usual if resets else value))

    def shake(self, begins, lasts, amount, strength):
        """Shakes the camera. `strength` says how much of that is left, for a share of the time from 0 to 1."""
        much = max((abs(n) for n in amount.values()), default=0) if isinstance(amount, dict) else 0
        if much and lasts:
            self.shakes.append((begins, lasts, much, strength))

    def start_timeline(self, i, now):
        director = self.nodes[i].director
        if director and i not in self._begun:
            self._begun.add(i)
            self._read_timeline(director, now)

    def _track(self, script, tree, thing, clips, director):
        exposed = dict(director["m_ExposedReferences"]["m_References"])

        def meant(field):
            found = field and (exposed.get(field["exposedName"]) or field["defaultValue"])
            return self.by_place(found["m_PathID"]) if found and found["m_PathID"] and not found["m_FileID"] else None

        for clip, fields, _ in clips:
            ends = clip.begins + clip.length
            if script in ("ControlTrack", "ControlRandomizedTrack"):
                source = meant(fields.get("sourceGameObject"))
                if source is not None:
                    self.controlled[source].append([clip.begins, ends])
                    for i in self.below(source):
                        self.start_timeline(i, clip.begins)
            elif script == "SoundTimelineTrack":
                source = meant(fields.get("m_AudioSource"))
                place = next((p for p, i in self._by_place.items() if i == source and p in self.sounds), None)
                if source is not None and place is not None:
                    self.stage.play_sound(place, clip.begins)
            elif script in ("CameraShaker2Track", "CameraShakerTrack"):
                about = fields["template"]
                keys = about["m_IntensityCurve"]["m_Curve"]
                self.shake(clip.begins, clip.length, about["m_Amount"], lambda x, keys=keys: curve_at(keys, x))
            elif script == "CameraOverlayTrack":
                _, at = gradient(fields["template"]["m_ambientColor"])
                self.shades.append((clip.begins, clip.length, at))
            elif script == "ActivationTrack" and thing is not None:
                self.controlled[thing].append([clip.begins, ends])
            elif script == "MaterialModifierTrack":
                pass
            elif script not in ("AnimationTrack", "ActivationTrack", "GroupTrack"):
                self.odd[f"track {script}"] += 1
        if script in ("AnimationTrack", "MaterialModifierTrack"):
            super()._track(script, tree, thing, clips, director)

    def shade(self, time):
        """What the board's colors are multiplied with."""
        now = last([(change.clip.begins, change) for change in self.ambient], time)
        color = now.at(time) if now else AMBIENT
        out = [color[c] / AMBIENT[c] for c in "rgb"]
        for begins, lasts, at in self.shades:
            if begins <= time < begins + lasts:
                *found, much = at((time - begins) / lasts)
                out = [n * (1 - much + much * c) for n, c in zip(out, found)]
        return out

    # Where things are

    def _above(self, i, time):
        if i == ACTOR:
            return last(self.actor.held, time)
        hung = last(self.hung.get(i, ()), time)
        return hung[0] if hung else ORIGIN if self.nodes[i].above is None else self.nodes[i].above

    def chain(self, thing, time):
        """A thing and all that move it because it is in them."""
        while thing != ORIGIN:
            yield thing
            thing = self._above(thing, time)

    def matrix(self, thing, time, still=False):
        """The place of a thing, or of the minion. If they are `still`, no animation has begun yet."""
        if thing in (ORIGIN, None):
            return NOWHERE
        if thing == ACTOR:
            return self.actor.at(time, still)
        return self._at(thing, time, still) if still else self.at(thing, time)

    @staticmethod
    def posed(poses, time, usual):
        """The place, turn and size of something that no animation moves."""
        out = []
        for what, value in zip(("place", "turn", "size"), usual):
            since, found = last([(at, (at, one)) for at, one in poses.get(what, ())], time, (-math.inf, None))
            if found:
                value = turned(found) if what == "turn" else found
            for begins, (lasts, aim, kind, back) in poses.get(f"{what} tween", ()):
                if begins < since - 0.001:
                    continue  # Something else has moved it after that.
                a, b = (aim, value) if back else (value, aim)
                share = ease(kind, (time - begins) / lasts) if lasts else float(time >= begins)
                value = [x + (y - x) * share for x, y in zip(a, b)]
            out.append(value)
        return out

    def playing(self, i, time, itself=True):
        """Like in Scene. Without `itself`, only what plays on the things above it counts."""
        out, own = [], self.nodes[i].path
        for node in self._up(i if itself else self.nodes[i].above):
            path = self.nodes[node].path
            name = crc(own[len(path) + 1 if path else 0 :] if node != i else "")
            found = last([(at, (at, one)) for at, one in self.started.get(node, ())], time)
            if found:
                begins, animation = found
                if begins == -math.inf:  # It starts as soon as the thing is there.
                    begins = last([(at, at) for at in self.wakes(node)], time)
                if begins is not None:
                    out.append((animation, inside_of(animation, time - begins), name))
            now = self.timeline.animation(node, time)
            if now:
                out.append((*now, name))
        return out

    def at(self, i, time):
        if not self._settled:
            return self._at(i, time)
        if (i, time) not in self._known:
            self._known[i, time] = self._at(i, time)
        return self._known[i, time]

    def _at(self, i, time, still=False):
        node = self.nodes[i]
        place, turn, size = self.posed(self.poses.get(i, {}), time, node.at)
        if node.above is None:  # The game puts the whole thing where the minion is.
            return matrix([0, 0, 0], IDENTITY, size)
        above, stayed = last(self.hung.get(i, ()), time) or (node.above, False)
        for animation, now, path in () if still or stayed else self.playing(i, time):
            place, turn, size = (x or y for x, y in zip(posed(animation, path, now), (place, turn, size)))
        return put_in(self.matrix(above, time, still), matrix(place, unit(turn), size))

    def moves(self, i):
        """Whether anything can change where a thing is."""
        return any(
            j in found for j in self._up(i) for found in (self.started, self.timeline.animations, self.hung, self.poses)
        )

    def changes(self, i):
        """Whether anything can change how a thing is painted."""
        return i in self.timeline.modifiers or any(
            j in found for j in self._up(i) for found in (self.started, self.timeline.animations)
        )

    # What can be seen

    def shows(self, i, time):
        return all(self._is_active(j, time) for j in self._up(i))

    def _is_active(self, i, time):
        on = last(self.active.get(i, ()), time, self.nodes[i].active)
        if i in self.controlled:
            on = any(begins <= time + 1e-6 < ends for begins, ends in self.controlled[i])
        for animation, now, path in self.playing(i, time, itself=False):
            value = animation.at(path, THING, crc("m_IsActive"), now)
            on = value[0] > 0.5 if value else on
        return on

    def wakes(self, i):
        """The times when a thing becomes active."""
        if i in self._woken:
            return self._woken[i]
        out, before = [], False
        for time in self._edges(i):
            on = self.shows(i, time)
            if on and not before:
                out.append(time)
            before = on
        if self._settled:
            self._woken[i] = out
        return out

    def sleeps(self, i, time):
        """When a thing that is active now stops being that."""
        return next((edge for edge in self._edges(i) if edge > time and not self.shows(i, edge)), math.inf)

    def _edges(self, i):
        """All times when a thing could appear or go away."""
        out = {0}
        for j in self._up(i):
            out |= {at for at, _ in self.active.get(j, ())} | {at for span in self.controlled.get(j, ()) for at in span}
            for animation in self._over(j):
                if any(kind == THING for _, kind, _ in animation.moved()):
                    out |= set(moments(LONGEST))
        return sorted(at for at in out if at >= 0)

    def _over(self, i):
        """The animations that can switch a thing on and off."""
        for node in self._up(self.nodes[i].above):
            yield from (animation for _, animation in self.started.get(node, ()))
            yield from (animation for _, animation in self.timeline.animations.get(node, ()))

    def draws(self, i, time):
        """Whether a thing is painted."""
        on = last(self.visible.get(i, ()), time, self.nodes[i].drawn)
        for animation, now, path in self.playing(i, time):
            for kind in RENDERERS:
                value = animation.at(path, kind, crc("m_Enabled"), now)
                on = value[0] > 0.5 if value else on
        return on and self.shows(i, time)

    def seen(self, i, length):
        """[[from, to], ...] for when a thing is painted, or None if that is always."""
        edges = {0, *(at for at, _ in self.visible.get(i, ())), *self._edges(i)}
        moving = [a for node in self._up(i) for _, a in self.started.get(node, ())]
        moving += [a for node in self._up(i) for _, a in self.timeline.animations.get(node, ())]
        if any(kind in RENDERERS and what == crc("m_Enabled") for a in moving for _, kind, what in a.moved()):
            edges |= set(moments(length))
        edges = [*sorted(edge for edge in edges if 0 <= edge < length), length]
        out = []
        for begins, ends in itertools.pairwise(edges):
            if self.draws(i, begins):
                if out and out[-1][1] == begins:
                    out[-1][1] = ends
                else:
                    out.append([begins, ends])
        return None if out == [[0, length]] else [rounded(span, 3) for span in out]

    def runs(self, i):
        """[[from, when it stops, when all is gone], ...] for the particles of a thing. Without an end it is infinite."""
        out = []
        for wakes in self.wakes(i):
            ends = self.sleeps(i, wakes)
            controlled = any(begins <= wakes < end for j in self._up(i) for begins, end in self.controlled.get(j, ()))
            begins = wakes if self.nodes[i].system["playOnAwake"] or controlled else None
            stops = math.inf
            for at, plays in self.emits.get(i, ()):
                if not wakes <= at < ends:
                    continue
                if plays and begins is None:
                    begins = at
                elif plays and stops < math.inf:
                    out.append([begins, stops, ends])
                    begins, stops = at, math.inf
                elif not plays and begins is not None:
                    stops = min(stops, at)
            if begins is not None:
                out.append([begins, stops, ends])
        return out
