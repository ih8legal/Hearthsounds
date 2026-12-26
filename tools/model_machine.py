"""Reads the state machines that run some of the first scenes on diamond cards. Newer scenes have a timeline instead.

Such a machine is always in one of its states. Most states play a part of the figure's recording, like "Idle" or
"Breakout". Meanwhile they change numbers of materials, and start animations of other things. A state that takes no time
is only there in passing, but it can change numbers too, and those stay.

In the recording those parts come one after the other, and the app shows all of it. So what a state does is put where
its part is, as if the scene had a timeline. In the game the machine picks what comes next at random.

One machine leaves the recording alone, which begins again whenever it is over. There the states come one after the
other, and then nothing happens until the recording is over again.

The machines are made with PlayMaker. A state has a list of actions, each with some parameters. What those are is kept
in more lists, one for each kind, and each parameter only says which kind it is and which place in the list.
"""

import math

from model_motion import Clip, curve_at, read_recording

# Which list has the parameters of a kind, by PlayMaker's number for it.
LISTS = {
    15: "fsmFloatParams",
    16: "fsmIntParams",
    18: "fsmStringParams",
    20: "fsmOwnerDefaultParams",
    22: "animationCurveParams",
}
ANIMATED = {"AnimateFloat", "AnimateFloatV2"}
STARTED = {"AnimatorPlayAction", "AnimatorPlaythroughAction"}
RIGHT, UP = 2, 3  # where a texture's offset is among the four numbers for its place


class Change:
    """Changes a number of a material while its clip lasts. It can take the place of a model_motion.Modifier."""

    def __init__(self, clip, piece, name, value):
        self.clip, self.piece, self.name, self._value = clip, piece, name, value

    def at(self, time):
        return self._value(time - self.clip.begins)


class Started(Clip):
    """A clip for an animation that an animator was told to play. When it is over it stays like it is at the end, or
    begins again."""

    def __init__(self, begins, length, animation):
        super().__init__(piece(begins, length))
        self._animation, self._lasts = animation, animation.ends - animation.begins

    def inner(self, time):
        inside = super().inner(time)
        inside = inside % self._lasts if self._animation.repeats else min(inside, self._lasts)
        return self._animation.begins + inside


def piece(begins, length):
    return {"m_Start": begins, "m_Duration": length, "m_TimeScale": 1, "m_ClipIn": 0}


def actions(state):
    """[(the action's name, {parameter: what the list has for it})] for what isn't switched off."""
    data, out = state["actionData"], []
    ends = [*data["actionStartIndex"][1:], len(data["paramName"])]
    for i, (name, first, last) in enumerate(zip(data["actionNames"], data["actionStartIndex"], ends)):
        given = {}
        for p in range(first, last):
            found, place = data.get(LISTS.get(data["paramDataType"][p]), ()), data["paramDataPos"][p]
            if 0 <= place < len(found):
                given[data["paramName"][p]] = found[place]
        if data["actionEnabled"][i]:
            out.append((name.split(".")[-1], given))
    return out


def plain(given, name, default=None):
    """The value of a parameter if it isn't a variable."""
    found = given.get(name)
    return default if not found or found["useVariable"] else found["value"]


def animated(name, given):
    """What a variable is at each second after an action has begun."""
    keys = given["animCurve"]["curve"]["m_Curve"]
    lasts = plain(given, "time") if name == "AnimateFloatV2" else None
    speed = keys[-1]["time"] / lasts if keys and lasts else 1  # The second kind stretches its curve to this time.
    return lambda time: curve_at(keys, time * speed)


def offset(right, up):
    return lambda time: {RIGHT: right(time), UP: up(time)}


def always(value):
    return lambda _: value


class State:
    """What a state of a machine does. `thing` gives the number of the thing that an action is for, or None."""

    def __init__(self, fields, variables, thing):
        self.plays, self.waits, self.starts, self.sets = None, 0, [], {}
        done = actions(fields)
        moving = {
            given["floatVariable"]["name"]: animated(name, given)
            for name, given in done
            if name in ANIMATED and given.get("floatVariable") and given.get("animCurve")
        }

        def value(found):
            """What a parameter is at each second after the state has begun."""
            if found["useVariable"] and found["name"] in moving:
                return moving[found["name"]]
            return always(variables.get(found["name"], 0) if found["useVariable"] else found["value"])

        for name, given in done:
            on = thing(given.get("gameObject") or given.get("m_GameObject"))
            if name == "Wait":
                self.waits = plain(given, "time", 0)
            if on is None:
                continue
            which = plain(given, "materialIndex", 0)
            if name == "VATPlayAction":
                self.plays = on, plain(given, "m_AnimName")
            elif name in STARTED:
                self.starts.append((on, plain(given, "m_StateName")))
            elif name == "SetMaterialFloat":
                self.sets[on, which, plain(given, "namedFloat")] = value(given["floatValue"])
            elif name == "SetTextureOffset":
                self.sets[on, which, plain(given, "namedTexture") + "_ST"] = offset(
                    value(given["offsetX"]), value(given["offsetY"])
                )


def walk(fields):
    """The names of a machine's states in the order in which they can come."""
    after = {state["name"]: [way["toState"] for way in state["transitions"]] for state in fields["states"]}
    seen, todo = [], [fields["startState"]]
    while todo:
        name = todo.pop(0)
        if name in after and name not in seen:
            seen.append(name)
            todo += after[name]
    return seen


def one_by_one(fields, states, animation):
    """[(a state, when it begins)] for a machine that plays no recording, and when all of them are over."""
    order, time = [], 0
    for state in (states[name] for name in walk(fields)):
        found = [animation(*start) for start in state.starts]
        lasts = max([state.waits, *(one.ends - one.begins for one in found if one)])
        if lasts:
            order.append((state, time))
            time += lasts
    return order, time


def by_part(script, states, figure):
    """[(a state, when it begins)] for a machine that plays the parts of a recording."""
    order = []
    for one in sorted(script["AnimationData"], key=lambda one: one["frameRange"]["x"]):
        playing = [state for state in states if state.plays == (figure, one["name"])]
        if playing:  # Of several states with the same part, the one that does the most.
            state = max(playing, key=lambda state: len(state.sets) + len(state.starts))
            # A few frames between the parts belong to none of them. There the part before goes on.
            first = one["frameRange"]["x"] if order else 0
            order.append((state, first / (script["OriginalFPS"] * script["AnimationSpeed"])))
    return order


def change_numbers(line, order, passing):
    """Adds what the states of a machine do to materials. `order` has [(a state, when it begins, how long it lasts)]."""

    def add(key, start, length, value):
        thing, which, name = key
        line.modifiers.setdefault(thing, []).append(Change(Clip(piece(start, length)), which, name, value))

    for state in passing:
        for key, value in state.sets.items():
            add(key, 0, math.inf, always(value(0)))
    for key in dict.fromkeys(key for state, *_ in order for key in state.sets):
        last = next(state.sets[key](length) for state, _, length in reversed(order) if key in state.sets)
        for state, start, length in order:
            # In a state that doesn't change it, it stays like it was at the end of the one before.
            value = state.sets.get(key, always(last))
            add(key, start, length, value)
            last = value(length)


def start_animations(line, order, whole, animation):
    """Adds the animations that the states of a machine start. `whole` is after how many seconds all begins again."""
    for thing in dict.fromkeys(thing for state, *_ in order for thing, _ in state.starts):
        begun = [(start, name) for state, start, _ in order for other, name in state.starts if other == thing]
        ends = [*(start for start, _ in begun[1:]), begun[0][0] + whole]
        for (start, name), end in zip(begun, ends):
            found = animation(thing, name)
            if found:
                # The last one goes on when all begins again.
                both = [(Started(begins, end - start, found), found) for begins in (start, start - whole)]
                line.animations.setdefault(thing, []).extend(both)
                line.placed.add(thing)


def read_machine(fields, thing, recordings, animation, line):
    """Adds what a machine does to `line`, a model_motion.Timeline.

    `thing` gives the number of the thing that an action is for, or None. `recordings` has the scripts with recordings
    by those numbers. `animation` gives what the animator of a thing plays in its state with a name, or None."""
    variables = {v["name"]: v["value"] for v in fields["variables"]["floatVariables"]}
    states = {state["name"]: State(state, variables, thing) for state in fields["states"]}
    figure = next((state.plays[0] for state in states.values() if state.plays), None)
    script = recordings.get(figure) if figure is not None else next(iter(recordings.values()), None)
    order, whole = [], 0
    if script:
        recording = read_recording(script)
        whole = recording["span"] / recording["rate"]
        if figure is None:
            order, ends = one_by_one(fields, states, animation)
            whole *= math.ceil(ends / whole)
            line.length = whole
        else:
            order = by_part(script, states.values(), figure)
    ends = [*(start for _, start in order[1:]), whole]
    order = [(state, start, end - start) for (state, start), end in zip(order, ends)]
    timed = [state for state, *_ in order]
    change_numbers(line, order, [state for state in states.values() if not state.plays and state not in timed])
    start_animations(line, order, whole, animation)
    for state, start, length in order:
        if state.plays and state.plays[1].lower().startswith("idle"):
            line.idle = [start, start + length]
