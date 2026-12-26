"""Reads the state machines that run some of the first scenes on diamond cards. Newer scenes have a timeline instead.

Such a machine is always in one of its states. Most states play a part of the figure's recording, like "Idle" or
"Breakout". Meanwhile they change numbers of materials, and start animations of other things. A state that doesn't play
anything is only there in passing, but it can change numbers too, and those stay.

In the recording those parts come one after the other, and the app shows all of it. So what a state does is put where
its part is, as if the scene had a timeline. In the game the machine picks what comes next at random.

The machines are made with PlayMaker. A state has a list of actions, each with some parameters. What those are is kept
in more lists, one for each kind, and each parameter only says which kind it is and which place in the list.
"""

from model_motion import Clip, curve_at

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


class Again(Clip):
    """A clip for an animation that starts again when it is over."""

    def __init__(self, begins, length, animation):
        super().__init__(piece(begins, length))
        self._lasts = animation.repeats and animation.ends - animation.begins

    def inner(self, time):
        inside = super().inner(time)
        return inside % self._lasts if self._lasts else inside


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


class State:
    """What a state of a machine does. `thing` gives the number of the thing that an action is for, or None."""

    def __init__(self, fields, variables, thing):
        self.plays, self.starts, self.sets = None, [], {}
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
            still = variables.get(found["name"], 0) if found["useVariable"] else found["value"]
            return lambda _: still

        for name, given in done:
            on = thing(given.get("gameObject") or given.get("m_GameObject"))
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


def offset(right, up):
    return lambda time: {RIGHT: right(time), UP: up(time)}


def always(value):
    return lambda _: value


def read_machine(fields, thing, recording, animation, line):
    """Adds what a machine does to `line`, a model_motion.Timeline.

    `recording` gives the script with the recording of a thing, and `animation` what the animator of a thing plays in
    its state with a name. Both can be None."""
    variables = {v["name"]: v["value"] for v in fields["variables"]["floatVariables"]}
    states = [State(state, variables, thing) for state in fields["states"]]
    figure = next((state.plays[0] for state in states if state.plays), None)
    script = recording(figure)
    if not script:
        return
    parts = []
    for one in sorted(script["AnimationData"], key=lambda one: one["frameRange"]["x"]):
        playing = [state for state in states if state.plays == (figure, one["name"])]
        if playing:  # Of several states with the same part, the one that does the most.
            state = max(playing, key=lambda state: len(state.sets) + len(state.starts))
            parts.append((state, one["frameRange"]["x"]))
    rate = script["OriginalFPS"] * script["AnimationSpeed"]
    # A few frames between the parts belong to none of them. There the part before goes on.
    edges = [0, *(first / rate for _, first in parts[1:]), script["OriginalFrameCount"] / rate]
    order = [(state, start, end - start) for (state, _), start, end in zip(parts, edges, edges[1:])]

    def change(key, start, length, value):
        what, which, name = key
        line.modifiers.setdefault(what, []).append(Change(Clip(piece(start, length)), which, name, value))

    for state in states:
        if not state.plays:
            for key, value in state.sets.items():
                change(key, 0, edges[-1], always(value(0)))
    for key in dict.fromkeys(key for state, *_ in order for key in state.sets):
        last = next(state.sets[key](length) for state, _, length in reversed(order) if key in state.sets)
        for state, start, length in order:
            if key in state.sets:
                change(key, start, length, state.sets[key])
                last = state.sets[key](length)
            else:  # It stays like it was at the end of the part before.
                change(key, start, length, always(last))
    for state, start, length in order:
        for what, name in state.starts:
            found = animation(what, name)
            if found:
                line.animations.setdefault(what, []).append((Again(start, length, found), found))
                line.placed.add(what)
        if state.plays[1].lower().startswith("idle"):
            line.idle = [start, start + length]
