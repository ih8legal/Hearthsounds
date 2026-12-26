#!/usr/bin/env python3
"""List how the current Hearthstone version lets its best minions come into play.

    pip install UnityPy==1.25.4
    python3 tools/entrances.py --out entrances

About a thousand minions have an entrance of their own. A card's definition names it as "m_CustomSummonSpellPath". Like
the effects in spell_effects.py, it is a prefab with a state machine, and most also have a timeline. They move the minion
and other things about, start particles and sounds, and shake the camera.

The result is a folder with a file for each entrance, whose name is the start of its SHA-1, and "entrances.json" with

- cards: {card: name of its file}
- sounds: {name of the file: [[clip, seconds, volume, maybe how long]]}
- voice: {name of the file: after how many seconds the minion's own sounds begin}, if that isn't right away

A file has what the app needs to play an entrance. Like the lists for whole cards and diamond cards it only has numbers
and places on Blizzard's server, and no picture or model.

- servers, files, pieces, textures, meshes: like in diamond_models.py. Some things have one of Unity's own meshes: -1 is a
  square, and -2 a flat one that is ten times as large.
- length: after how many seconds nothing is left of it.
- lands: after how many seconds the minion is in its place.
- card: where the minion is: "at" is like for things, and "when" like there.
- shake: how far the camera is moved about, as moments with [second, how far].
- shade: the color that everything around the minion is multiplied with, as moments with [second, red, green, blue].
- things: like in diamond_models.py, in the order in which they are painted. Things with "system" are particles, see
  particles.py. They have no mesh, or the one that each of the particles is. "plays" has [from, until it makes no new
  ones, until all are gone], and the last two are null if that never happens.

All places are around the middle of the minion's place on the board: to the right, up from the board, and away from us.
"""

import argparse
import collections
import hashlib
import json
import math
import pathlib
import sys
import traceback

import particles
from card_frames import NOWHERE, matrix, rounded
from card_frames import times as put_in
from card_links import number, read_tables
from diamond_models import OPAQUE, Models, Scene, changes, digits, moments, moving, setting, tidy, unit, windows
from game_files import Game, check, unpack
from game_parts import Parts
from model_machine import Started
from model_motion import DEGREES, PLACE, SIZE, THING, TRANSFORM, TURN, Clip, Timeline, crc, curve_at
from model_paints import paint
from spell_effects import Cast, Reading, read_things, references
from unity_file import Reader, UnityFile

SUMMON = "m_CustomSummonSpellPath"
ACTOR, ORIGIN = "actor", "origin"
LONGEST = 9  # seconds
AFTER = 3  # how many seconds of it still matter when the minion is in its place
BUILT_IN = {10210: -1, 10209: -2}  # Unity's own meshes, by their place in the file that every game has
IDENTITY = [0, 0, 0, 1]
RENDERER = (23, 137, 199)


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


def turned(degrees):
    """Like in diamond_models.py, for a place that says its angles as x, y and z."""
    from diamond_models import turned as made

    return made([degrees[axis] for axis in "xyz"] if isinstance(degrees, dict) else degrees)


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
            if name.startswith("material."):
                name, _, part = name.removeprefix("material.").partition(".")
                self._materials[path][name, "rgba".find(part) if part in tuple("rgba") else "xyzw".find(part)] = found
            else:
                self._numbers[path, one["classID"], crc(name)][0] = found
        self.begins, self.ends = 0, max(ends)
        self.repeats = tree.get("m_WrapMode") == 2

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
            kept = [given.get(f"resetActor{what}") for what in ("Position", "Rotation", "Scale")]
            self.show.actor.put(now, above, *kept)

    def do_FinalizeCustomSpawn(self, given, now):
        self.show.actor.put(now, ORIGIN, True, True, True)
        self.show.actor.rests = now

    def do_ActorSetVisibilityRecursiveAction(self, given, now):
        self._show(given.get("m_GameObject"), given.get("m_Visible"), True, now)

    def do_ActorSetVisibility(self, given, now):
        self._show(given.get("m_ActorObject"), given.get("m_Visible"), True, now)

    def _show(self, given, visible, below, now):
        thing = self.thing(given)
        visible = bool(self.now(visible, now))
        if thing == ACTOR:
            self.show.actor.shown.append((now, visible))
        elif isinstance(thing, int):
            for i in self.show.below(thing) if below else [thing]:
                self.show.visible[i].append((now, visible))

    # Other things

    def do_SetVisibilityRecursiveAction(self, given, now):
        self._show(given.get("gameObject"), given.get("visible"), self.now(given.get("includeChildren"), now, True), now)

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
        if thing == ACTOR and above != ACTOR:
            self.show.actor.put(now, above, *kept, stays=stays)
        elif isinstance(thing, int) and thing != above:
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
        self.show.pose(now, self.thing(given.get("gameObject")), "place", self._vector(given, now), given.get("space") == 0)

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
        self.show.tween(begins, lasts, thing, what, [aim[a] for a in "xyz"], given.get("easeType") or 0, back)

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
        self._change(given, now, self.now(given.get("namedFloat"), now, ""), self.value(given.get("floatValue")), things)

    # The camera and the end

    def do_MainCameraShakerAction(self, given, now):
        amount = self.now(given.get("m_Amount"), now, {})
        lasts, waits = self.now(given.get("m_Time"), now) or 0, self.now(given.get("m_Delay"), now) or 0
        self.show.shake(now + waits, lasts, amount, lambda share: 1 - share)

    def do_CameraShakerAction(self, given, now):
        curve = given.get("m_IntensityCurve") or {}
        keys, lasts = curve.get("keys") or [], curve.get("lasts", 0)
        waits = self.now(given.get("m_Delay"), now) or 0
        self.show.shake(now + waits, lasts, self.now(given.get("m_Amount"), now, {}), lambda x: curve_at(keys, x * lasts))

    def do_SpellFinishAction(self, given, now):
        if self.finished is None:
            self.finished = now + (self.now(given.get("m_Delay"), now) or 0)

    def do_ActivatePlaySoundSpellsAction(self, given, now):
        self.voice = now


# Where the middle of the board is in the game's world. Things that cover all of it are put there.
CENTER = [-7.79, -0.05, -5.46]
STAYS = ([0, 0, 0], IDENTITY, [1, 1, 1])


class Actor:
    """The minion itself. The app shows a whole card in its place."""

    def __init__(self):
        self.shown = []  # (when, whether it can be seen)
        self.held = [(-math.inf, (ORIGIN, NOWHERE))]  # (when, (what moves it, its place there))
        self.poses = {"place": [], "turn": [], "size": []}
        self.playing = []  # (when, animation)
        self.names = {}  # animations that were added to it
        self.rests, self.show = None, None

    def put(self, now, above, place, turn, size, stays=False):
        """Lets something else move it. What isn't reset is like it was in the world, or like it was at the last one."""
        before = self.show.matrix(ACTOR, now)
        if stays and not (place and turn and size):
            own = put_in(inverse(self.show.matrix(above, now)), before)
            if place:
                own = [0 if i % 4 == 3 else n for i, n in enumerate(own)]
        else:
            own = NOWHERE
        self.held.append((now, (above, own)))
        for name, resets in (("place", place), ("turn", turn), ("size", size)):
            if resets or stays:
                self.poses[name].append((now, None))


class Show(Scene):
    """An entrance: a prefab, and what its machine and its timeline do with it."""

    def __init__(self, parts, thing):
        self.parts, self.file = parts, thing[0]
        self.nodes, self._by_place, self._paths = [], {}, {}
        self.timeline, self.free, self.odd = Timeline(), {}, collections.Counter()
        self.actor = Actor()
        self.actor.show = self
        self._walk(thing[1], None, "")
        empty = lambda: collections.defaultdict(list)  # noqa: E731
        self.active, self.visible, self.emits, self.hung, self.tweens = (empty() for _ in range(5))
        self.poses, self.started, self.names = collections.defaultdict(lambda: collections.defaultdict(list)), empty(), {}
        self.controlled = empty()  # {thing: [[from, to], ...]} for what a timeline switches on
        self.begun = {}  # when the timeline that controls a thing began
        self.shakes, self.shades, self._known = [], [], {}
        effect = Reading(parts.file(thing[0])).effect(thing[1])
        self.stage = Stage(self, self._sounds(thing, effect), parts.beside)
        for i, node in enumerate(self.nodes):
            if node.director and node.director.get("m_InitialState") == 1:
                self.start_timeline(i, 0)
        for i, node in enumerate(self.nodes):
            if node.animates and node.machine is None:
                animation = self.state(i, None)
                if animation:
                    self.started[i].append((-math.inf, animation))
        self.stage.play(thing, 0)
        self._known = {}
        rests = [t for t in (self.actor.rests, self.stage.finished) if t is not None]
        self.lands = max(rests, default=0)

    def _sounds(self, thing, effect):
        """The effect itself, and everything that it can play."""
        things, todo = {thing: ("effect", effect)}, []
        for state in (effect["machine"] or {"states": {}})["states"].values():
            for name, given in state["does"]:
                todo += references(given) if "Audio" in name else []
        for inner, place in todo:
            name = self.parts.beside(thing[0], inner) if inner else thing[0]
            if name and (name, place) not in things:
                found = read_things(self.parts.file(name), {place}).get(place)
                if found:
                    things[name, place] = found
        self.effect = effect
        return things

    # Reading the prefab

    def _component(self, node, kind, place):
        tree = self.parts.file(self.file).tree(place)
        if kind == "ParticleSystem":
            node.system = tree
        elif kind == "ParticleSystemRenderer":
            node.face, node.drawn, node.order = tree, bool(tree["m_Enabled"]), tree["m_SortingOrder"]
            node.materials = [self.parts.follow(self.file, m) for m in tree["m_Materials"]]
            if tree["m_RenderMode"] == 4:
                node.mesh = self._mesh(tree["m_Mesh"])
        elif kind == "Animation":
            node.old = [ref for ref in (*tree["m_Animations"], tree["m_Animation"]) if ref["m_PathID"]]
            node.old_plays = bool(tree["m_PlayAutomatically"] and tree["m_Enabled"]) and tree["m_Animation"]

    def _mesh(self, reference):
        """A mesh, or the number of one of Unity's own."""
        found = self.parts.follow(self.file, reference)
        return found or BUILT_IN.get(reference["m_PathID"])

    def by_place(self, place):
        return self._by_place.get(place)

    def below(self, i):
        """A thing and everything below it."""
        out = [i]
        for j in range(i + 1, len(self.nodes)):
            if self.nodes[j].above in out:
                out.append(j)
        return out

    def state(self, i, name):
        return self._animation(i, name)

    def old_animation(self, thing, name):
        """The older animation with a name that is on a thing. Without a name, it is its first."""
        added = self.actor.names if thing == ACTOR else self.names.get(thing, {})
        if name in added:
            return added[name]
        if not isinstance(thing, int):
            return None
        for reference in getattr(self.nodes[thing], "old", ()):
            found = self._old(reference)
            if found and (not name or found[0] == name):
                return found[1]
        return None

    def _old(self, reference):
        thing = self.parts.follow(self.file, reference) if isinstance(reference, dict) else reference
        if thing not in self._known:
            tree = self.parts.tree(thing) if thing else None
            self._known[thing] = tree and (tree["m_Name"], OldAnimation(tree))
        return self._known[thing]

    def add_animation(self, thing, name, clip):
        inner, place = clip
        file = self.parts.beside(self.file, inner) if inner else self.file
        found = self._old((file, place)) if file else None
        if found:
            (self.actor.names if thing == ACTOR else self.names.setdefault(thing, {}))[name] = found[1]

    # What happens

    def start(self, now, thing, animation):
        (self.actor.playing if thing == ACTOR else self.started[thing]).append((now, animation))

    def pose(self, now, thing, what, values, in_world=False):
        if thing is None or thing == ORIGIN or all(value is None for value in values):
            return
        if what == "place" and in_world:
            above = self.actor.held[-1][1][0] if thing == ACTOR else self._above(thing, now)
            before = self.matrix(thing, now)
            place = [b if v is None else v - c for v, c, b in zip(values, CENTER, before[3::4])]
            back = inverse(self.matrix(above, now))
            values = [sum(r * p for r, p in zip(back[k : k + 3], place)) + back[k + 3] for k in (0, 4, 8)]
        elif what == "turn" and in_world and isinstance(thing, int):
            above = self.matrix(self._above(thing, now), now)
            if above != NOWHERE and self.nodes[thing].above is not None:
                self.odd["turned in the world"] += 1
        (self.actor.poses if thing == ACTOR else self.poses[thing])[what].append((now, values))

    def tween(self, begins, lasts, thing, what, aim, kind, back):
        (self.actor.poses if thing == ACTOR else self.poses[thing]).setdefault(f"{what} tween", []).append(
            (begins, (lasts, aim, kind, back))
        )

    def hang(self, now, thing, above, place, turn, size, stays):
        """Lets something else move a thing."""
        before = self.matrix(thing, now)
        own = put_in(inverse(self.matrix(above, now)), before) if stays else None
        self.hung[thing].append((now, (above, own)))
        if place:
            self.poses[thing]["place"].append((now, [0, 0, 0]))
        if turn:
            self.poses[thing]["turn"].append((now, [0, 0, 0]))

    def shake(self, begins, lasts, amount, strength):
        much = max((abs(n) for n in amount.values()), default=0) if isinstance(amount, dict) else 0
        if much and lasts:
            self.shakes.append((begins, lasts, much, strength))

    def start_timeline(self, i, now):
        director = self.nodes[i].director
        if director and i not in self.begun:
            self.begun[i] = now
            self._read_timeline(director, now)

    def _track(self, script, tree, thing, clips, director):
        exposed = {name: found for name, found in director["m_ExposedReferences"]["m_References"]}

        def meant(field):
            found = exposed.get(field["exposedName"]) or field["defaultValue"]
            return self.by_place(found["m_PathID"]) if found["m_PathID"] and not found["m_FileID"] else None

        if script in ("ControlTrack", "ControlRandomizedTrack"):
            for clip, fields, _ in clips:
                source = meant(fields["sourceGameObject"]) if fields.get("sourceGameObject") else None
                if source is not None:
                    self.controlled[source].append([clip.begins, clip.begins + clip.length])
        elif script == "SoundTimelineTrack":
            for clip, fields, _ in clips:
                source = meant(fields["m_AudioSource"]) if fields.get("m_AudioSource") else None
                if source is not None:
                    self._heard(source, clip.begins)
        elif script in ("CameraShaker2Track", "CameraShakerTrack"):
            for clip, fields, _ in clips:
                about = fields["template"]
                keys = about["m_IntensityCurve"]["m_Curve"]
                self.shake(clip.begins, clip.length, about["m_Amount"], lambda x, keys=keys: curve_at(keys, x))
        elif script == "CameraOverlayTrack":
            for clip, fields, _ in clips:
                self.shades.append((clip.begins, clip.length, fields["template"]))
        elif script == "ActivationTrack":
            if thing is not None:
                self.controlled[thing] += [[clip.begins, clip.begins + clip.length] for clip, *_ in clips]
        elif script == "AnimationTrack":
            super()._track(script, tree, thing, clips, director)
        elif script != "GroupTrack":
            self.odd[script] += 1

    def _heard(self, source, at):
        """A sound of a timeline."""
        place = next((p for p, i in self._by_place.items() if i == source and p in self.effect["sounds"]), None)
        if place is not None:
            self.stage.play_sound(place, at)

    # Where things are

    def _above(self, i, time):
        hung = last(self.hung.get(i, ()), time)
        return hung[0] if hung else self.nodes[i].above if self.nodes[i].above is not None else ORIGIN

    def matrix(self, thing, time):
        """The place of a thing, or of the minion."""
        if thing == ORIGIN or thing is None:
            return NOWHERE
        if thing == ACTOR:
            return self._actor(time)
        return self.at(thing, time)

    def _pose(self, poses, time, usual):
        """The place, turn and size of something without any animation."""
        out = []
        for what, value in zip(("place", "turn", "size"), usual):
            found = last(poses.get(what, ()), time)
            if found:
                now = [v if v is not None else u for v, u in zip(found, value if what != "turn" else [0, 0, 0])]
                value = turned(now) if what == "turn" else now
            for begins, (lasts, aim, kind, back) in poses.get(f"{what} tween", ()):
                if time >= begins and what != "turn":
                    share = ease(kind, (time - begins) / lasts) if lasts else 1
                    a, b = (aim, value) if back else (value, aim)
                    value = [x + (y - x) * share for x, y in zip(a, b)]
                elif back and what != "turn":
                    value = aim
            out.append(value)
        return out

    def _actor(self, time):
        above, own = last(self.actor.held, time)
        place, turn, size = self._pose(self.actor.poses, time, STAYS)
        playing = last(self.actor.playing, time)
        out = put_in(self.matrix(above, time), own)
        if playing:
            begins = next(t for t, a in reversed(self.actor.playing) if a is playing)
            inside = self._inside(playing, time - begins)
            for path in sorted({p for p, kind, _ in playing._numbers if kind == TRANSFORM}, key=lambda p: p != crc("")):
                own = [playing.at(path, TRANSFORM, what, inside) for what in (PLACE, TURN, DEGREES, SIZE)]
                spin = own[1] or (turned(own[2]) if own[2] else turn)
                out = put_in(out, matrix(own[0] or place, unit(spin), own[3] or size))
                break
            else:
                out = put_in(out, matrix(place, turn, size))
            return out
        return put_in(out, matrix(place, unit(turn), size))

    @staticmethod
    def _inside(animation, time):
        lasts = (animation.ends - animation.begins) or 1
        return animation.begins + (time % lasts if animation.repeats else min(max(time, 0), lasts))

    def playing(self, i, time):
        out, node = [], i
        while node is not None:
            found = last(self.started.get(node, ()), time)
            own = self.nodes[node].path
            path = crc(self.nodes[i].path[len(own) + 1 if own else 0 :] if node != i else "")
            if found:
                begins = next(t for t, a in reversed(self.started[node]) if a is found)
                out.append((found, self._inside(found, time - max(begins, 0)), path))
            now = self.timeline.animation(node, time)
            if now:
                out.append((*now, path))
            node = self.nodes[node].above
        return out

    def at(self, i, time):
        key = i, time
        if key not in self._known:
            self._known[key] = self._at(i, time)
        return self._known[key]

    def _at(self, i, time):
        node = self.nodes[i]
        place, turn, size = self._pose(self.poses.get(i, {}), time, node.at)
        if node.above is None:
            return matrix([0, 0, 0], IDENTITY, size)
        hung = last(self.hung.get(i, ()), time)
        if hung and hung[1]:
            return put_in(self.matrix(hung[0], time), hung[1])
        for animation, now, path in self.playing(i, time):
            from diamond_models import posed

            place, turn, size = (x or y for x, y in zip(posed(animation, path, now), (place, turn, size)))
        return put_in(self.matrix(self._above(i, time), time), matrix(place, unit(turn), size))

    def moves(self, i):
        """Whether anything can change where a thing is."""
        while isinstance(i, int):
            if i in self.started or i in self.timeline.animations or i in self.hung or i in self.poses:
                return True
            i = self.nodes[i].above
        return False

    # What can be seen

    def shows(self, i, time):
        while i is not None:
            if not self._is_active(i, time):
                return False
            i = self.nodes[i].above
        return True

    def _is_active(self, i, time):
        on = last(self.active.get(i, ()), time, self.nodes[i].active)
        if i in self.controlled:
            on = any(begins <= time + 1e-6 < ends for begins, ends in self.controlled[i])
        for animation, now, path in self.playing(i, time):
            value = animation.at(path, THING, crc("m_IsActive"), now)
            on = value[0] > 0.5 if value else on
        return on

    def draws(self, i, time):
        """Whether a thing is painted."""
        on = last(self.visible.get(i, ()), time, self.nodes[i].drawn)
        for animation, now, path in self.playing(i, time):
            for kind in RENDERER:
                value = animation.at(path, kind, crc("m_Enabled"), now)
                on = value[0] > 0.5 if value else on
        return on and self.shows(i, time)

    def material(self, i, piece, material, time):
        names = {crc(name) & 0x0FFFFFFF: (name, parts) for name, parts in material["names"].items()}
        now = {}
        for animation, inside, path in self.playing(i, time):
            now |= animation.material(path, names, inside)
        return now | self.timeline.numbers(i, piece, time)


Stage.play_sound = None  # see below
