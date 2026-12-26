"""Turns Unity's particle systems into numbers that the app can play.

A system has these numbers, but only the ones that do something. Seconds and angles are like in Unity, so angles are in
degrees for shapes and in radians for the particles themselves:

- lasts, loops, delay, pace (how fast its time goes), most (how many particles there can be), warm (it starts as if it had
  run for once already)
- world: its particles stay where they are when the system moves. scaling: 0 if it is as large as everything above it
  makes it, 1 if only its own size counts, and 2 if that is only so for where its particles begin.
- rate: how many particles come in a second. far: how many for each unit that the system moves.
- bursts: [{at, count, times, every, likely}, ...]: when, how many, how often, how many seconds in between, and how likely
- shape: where particles begin and which way they fly, see below. Without one they all begin in the middle.
- life, speed, size, turn, color, gravity: what a particle starts with. Size and turn are {x, y, z} if each direction has
  its own. flips: the share of particles that turn the other way.
- grows, spins, fades: what becomes of the size, turn and color over a particle's life. Size and color are multiplied with
  that, and "spins" is how fast it turns.
- moves: {x, y, z, orbit, around, out, times, world}. This speed comes on top of a particle's own.
- pulls: {x, y, z, world}: how much faster it gets in each second.
- brakes: {most, x, y, z, world, damp, drag, bySize, bySpeed}: how it is slowed down.
- inherits: {always, share}: how much it gets of the speed that the system moves with, once or always.
- noise: {strength, x, y, z, often, octaves, weaker, denser, scrolls, moves, turns, sizes, calm}
- sheet: {across, down, frame, start, cycles, row}: its texture has several pictures. "row" is there if only one row is
  used: -1 for any, or which one.
- spinsBySpeed: {turn, from, to}: how fast it turns, for its speed between those two.
- subs: [{system, dies, takes, likely}, ...]: other systems that start at a particle, or where it dies, and what they take
  along: 1 for its color, 2 for its size, 4 for its turn, or the sum.
- trail: the ribbons that its particles leave behind. ribbon: there is only one, through all of them. ratio: the share of
  particles that have one. life: for how much of a particle's life it stays where the particle was. apart: how far the
  places are from each other that it goes through. tiles: how its texture lies on it: 0 once for all of it, 1 once for
  each unit, 2 once with the same share for each place, 3 once for each place. dies: it is gone as soon as its particle
  is. bySize and tinted: it is as wide as the particle, and has its color. fades: its color over the particle's life.
  width and color: from the particle to its other end.
- face: how it is painted: {mode, align, pivot, stretch, flip, largest}. The modes are 0 for a square that looks at us, 1 for
  one that is stretched along its way, 2 for one that lies flat, 3 for one that stands, and 4 for a mesh.

A number that isn't always the same can be

- [lowest, highest]: each particle has its own, anywhere in between.
- [[time, number], ...]: it changes over the time that the system lasts, or over a particle's life. That goes from 0 to 1.
- [[time, lowest, highest], ...]: both.

A color is the same with four numbers instead of one: [red, green, blue, alpha], and always a list of moments if there
are two of them. {"any": [[time, ...], ...]} is any of the colors in there.

A shape has a type, by Unity's number for it: 0 ball, 2 half a ball, 4 cone, 5 box, 6 mesh, 8 cone with a depth, 10 circle,
12 edge, 15 and 16 box from its sides and edges, 17 ring, 18 flat box. Then angle, length, radius, thick (which share of the
radius is used), donut, arc, spread (0 for anywhere, 1 for one after the other, 2 for there and back, 3 for even places),
place, turn, scale, and how much of its direction is random, points away from the middle, or how far its place is random.
"""

import math

from model_motion import curve_at, needed

CONSTANT, CURVE, TWO_CURVES, TWO_CONSTANTS = range(4)
COLOR, GRADIENT, TWO_COLORS, TWO_GRADIENTS, ANY_COLOR = range(5)
STEPS = 32
MOST = 5  # digits
ON_A_MESH = 6  # Unity's number for the shape where particles begin on a mesh


def number(value, digits=MOST):
    value = float(f"{value:.{digits}g}") if abs(value) > 1e-6 else 0
    return int(value) if value == int(value) else value


def rows(times, made, tolerance):
    """Only the moments that matter."""
    points = [[time, *values] for time, values in zip(times, made)]
    if all(point[1:] == points[0][1:] for point in points):
        points = points[:1]
    keep = needed(points, tolerance) if len(points) > 1 else [0]
    return [[number(x, 4) for x in points[i]] for i in keep]


def curve(field, times=1):
    """A number of a system, see above. `times` is multiplied with it."""
    state, high, low = field["minMaxState"], field["scalar"] * times, field["minScalar"] * times
    if state == CONSTANT:
        return number(high)
    if state == TWO_CONSTANTS:
        return number(high) if low == high else [number(low), number(high)]
    curves = [(field["maxCurve"]["m_Curve"], high)]
    if state == TWO_CURVES:  # Unity uses the same scale for both of them.
        curves.insert(0, (field["minCurve"]["m_Curve"], high))
    curves = [(sorted(keys, key=lambda key: key["time"]), scale) for keys, scale in curves]
    if not all(keys for keys, _ in curves):
        return number(high)
    at = sorted(
        {i / STEPS for i in range(STEPS + 1)}
        | {key["time"] for keys, _ in curves for key in keys if 0 <= key["time"] <= 1}
    )
    made = [[curve_at(keys, time) * scale for keys, scale in curves] for time in at]
    largest = max(abs(x) for row in made for x in row)
    found = rows(at, made, largest * 0.01 or 1)
    if len(found) == 1:
        return found[0][1] if len(found[0]) == 2 else found[0][1:]
    return found


def curves(fields, separate, first, others, times=1):
    """One number for all directions, or one for each."""
    if not separate:
        return curve(fields[first], times)
    return {axis: curve(fields[name], times) for axis, name in zip("xyz", others)}


def gradient(fields):
    """The times that matter in one of Unity's color gradients, and a function that gives the color at a time, all from
    0 to 1. Unity keeps up to eight colors and eight alphas for that, with their times from 0 to 65535."""
    own = [fields[f"key{i}"] for i in range(8)]
    colors = [(fields[f"ctime{i}"] / 65535, [own[i][c] for c in "rgb"]) for i in range(fields["m_NumColorKeys"])]
    alphas = [(fields[f"atime{i}"] / 65535, [own[i]["a"]]) for i in range(fields["m_NumAlphaKeys"])]
    steps = fields.get("m_Mode") == 1

    def at(keys, time):
        after = next((i for i, (when, _) in enumerate(keys) if when >= time), len(keys) - 1)
        if after == 0 or steps or keys[after][0] < time:
            return keys[after][1]
        (a, x), (b, y) = keys[after - 1], keys[after]
        share = (time - a) / ((b - a) or 1)
        return [p + (q - p) * share for p, q in zip(x, y)]

    times = {time for time, _ in [*colors, *alphas]} | {0, 1}
    if steps:
        times |= {min(time + 1e-4, 1) for time in times}
    return times, lambda time: [*at(colors, time), *at(alphas, time)]


def color(field):
    """A color of a system, see above."""
    state = field["minMaxState"]
    high, low = ([number(field[name][c], 4) for c in "rgba"] for name in ("maxColor", "minColor"))
    if state == COLOR:
        return high
    if state == TWO_COLORS:
        return high if low == high else [[0, *low, *high]]
    found = [gradient(field["maxGradient"])]
    if state == TWO_GRADIENTS:
        found.insert(0, gradient(field["minGradient"]))
    times = sorted(set().union(*(times for times, _ in found)))
    made = rows(times, [[x for _, at in found for x in at(time)] for time in times], 0.004)
    if state == ANY_COLOR:
        return {"any": made}
    return made[0][1:] if len(made) == 1 and state == GRADIENT else made


def is_always(value, wanted):
    """Whether a number of a system is always this one."""
    if isinstance(value, list):
        inside = [x for row in value for x in row[1:]] if value and isinstance(value[0], list) else value
        return all(is_always(x, wanted) for x in inside)
    return value == wanted


def _xyz(fields):
    return [number(fields[axis]) for axis in "xyz"]


def _directions(fields, names="xyz"):
    """{direction: number} for the ones that aren't nothing."""
    made = {name[-1].lower(): curve(fields[name]) for name in names}
    return {name: value for name, value in made.items() if not is_always(value, 0)}


def _burst(fields):
    out = {"at": number(fields["time"]), "count": curve(fields["countCurve"])}
    given = {
        "times": (fields["cycleCount"], 1),
        "every": (number(fields["repeatInterval"]) if fields["cycleCount"] != 1 else 0, 0),
        "likely": (number(fields["probability"]), 1),
    }
    return out | {name: value for name, (value, usual) in given.items() if value != usual}


def shape(fields):
    kind = fields["type"]
    out = {"type": kind}
    given = {
        "angle": (number(fields["angle"]), 0),
        "length": (number(fields["length"]), 0),
        "radius": (number(fields["radius"]["value"]), 1),
        "thick": (number(fields["radiusThickness"]), 1),
        "donut": (number(fields["donutRadius"]), 0),
        "arc": (number(fields["arc"]["value"]), 360),
        "spread": (fields["arc"]["mode"], 0),
        "spreadSpeed": (curve(fields["arc"]["speed"]) if fields["arc"]["mode"] in (1, 2) else 1, 1),
        "place": (_xyz(fields["m_Position"]), [0, 0, 0]),
        "turn": (_xyz(fields["m_Rotation"]), [0, 0, 0]),
        "scale": (_xyz(fields["m_Scale"]), [1, 1, 1]),
        "walls": (_xyz(fields["boxThickness"]), [0, 0, 0]),
        "random": (number(fields["randomDirectionAmount"]), 0),
        "outward": (number(fields["sphericalDirectionAmount"]), 0),
        "scatter": (number(fields["randomPositionAmount"]), 0),
        "aligned": (bool(fields["alignToDirection"]), False),
    }
    return out | {name: value for name, (value, usual) in given.items() if value != usual}


def _velocity(fields):
    out = _directions(fields)
    orbit = {axis.lower(): curve(fields[f"orbital{axis}"]) for axis in "XYZ"}
    if not all(is_always(turn, 0) for turn in orbit.values()):
        out["orbit"] = orbit
        out["around"] = {axis.lower(): curve(fields[f"orbitalOffset{axis}"]) for axis in "XYZ"}
    if not is_always(curve(fields["radial"]), 0):
        out["out"] = curve(fields["radial"])
    if not is_always(curve(fields["speedModifier"]), 1):
        out["times"] = curve(fields["speedModifier"])
    if out and fields["inWorldSpace"]:
        out["world"] = True
    return out


def _brakes(fields):
    out = {}
    if fields["dampen"]:
        out["damp"] = number(fields["dampen"])
        if fields["separateAxis"]:
            out |= {axis: curve(fields[axis]) for axis in "xyz"}
        else:
            out["most"] = curve(fields["magnitude"])
    if not is_always(curve(fields["drag"]), 0):
        out["drag"] = curve(fields["drag"])
        out |= {"bySize": True} if fields["multiplyDragByParticleSize"] else {}
        out |= {"bySpeed": True} if fields["multiplyDragByParticleVelocity"] else {}
    return out


def _noise(fields):
    if fields["separateAxes"]:
        out = _directions(fields, ("strength", "strengthY", "strengthZ"))
        if "h" in out:
            out["x"] = out.pop("h")
    else:
        strength = curve(fields["strength"])
        out = {} if is_always(strength, 0) else {"strength": strength}
    if not out:
        return {}
    out["often"] = number(fields["frequency"])
    if fields["octaves"] > 1:
        out |= {
            "octaves": fields["octaves"],
            "weaker": number(fields["octaveMultiplier"]),
            "denser": number(fields["octaveScale"]),
        }
    given = {
        "scrolls": (curve(fields["scrollSpeed"]), 0),
        "moves": (curve(fields["positionAmount"]), 1),
        "turns": (curve(fields["rotationAmount"]), 0),
        "sizes": (curve(fields["sizeAmount"]), 0),
    }
    out |= {name: value for name, (value, usual) in given.items() if not is_always(value, usual)}
    if fields["damping"]:
        out["calm"] = True
    return out


def _sheet(fields):
    out = {"across": fields["tilesX"], "down": fields["tilesY"], "frame": curve(fields["frameOverTime"])}
    start = curve(fields["startFrame"])
    if not is_always(start, 0):
        out["start"] = start
    if fields["cycles"] != 1:
        out["cycles"] = number(fields["cycles"])
    if fields["animationType"] == 1:
        out["row"] = -1 if fields.get("rowMode", 1) == 1 else fields["rowIndex"]
    return out


def trail(fields):
    """The ribbon that a system's particles leave behind, or None."""
    fields = fields["TrailModule"]
    if not fields["enabled"]:
        return None
    out = {
        "ribbon": fields["mode"] == 1,
        "ratio": number(fields["ratio"]),
        "life": curve(fields["lifetime"]),
        "apart": number(fields["minVertexDistance"]),
        "tiles": fields["textureMode"],
        "dies": bool(fields["dieWithParticles"]),
        "bySize": bool(fields["sizeAffectsWidth"]),
        "tinted": bool(fields["inheritParticleColor"]),
        "fades": color(fields["colorOverLifetime"]),
        "width": curve(fields["widthOverTrail"]),
        "color": color(fields["colorOverTrail"]),
    }
    return {name: value for name, value in out.items() if value is not False}


def face(fields):
    """How a system's particles are painted, from its renderer."""
    out = {"mode": fields["m_RenderMode"]}
    given = {
        "align": (fields["m_RenderAlignment"], 0),
        "pivot": (_xyz(fields["m_Pivot"]), [0, 0, 0]),
        "flip": (_xyz(fields["m_Flip"]), [0, 0, 0]),
        "largest": (number(fields["m_MaxParticleSize"]), 0.5),
    }
    out |= {name: value for name, (value, usual) in given.items() if value != usual}
    if out["mode"] == 1:
        out["stretch"] = [number(fields["m_VelocityScale"]), number(fields["m_LengthScale"])]
    return out


def system(fields):
    """The numbers of a particle system, without its place, paint and `subs`."""
    start = fields["InitialModule"]
    out = {
        "lasts": number(fields["lengthInSec"]),
        "life": curve(start["startLifetime"]),
        "speed": curve(start["startSpeed"]),
        "size": curves(start, start["size3D"], "startSize", ("startSize", "startSizeY", "startSizeZ")),
        "turn": curves(
            start, start["rotation3D"], "startRotation", ("startRotationX", "startRotationY", "startRotation")
        ),
        "color": color(start["startColor"]),
        "most": start["maxNumParticles"],
    }
    given = {
        "delay": (curve(fields["startDelay"]), 0),
        "loops": (bool(fields["looping"]), False),
        "warm": (bool(fields["prewarm"] and fields["looping"]), False),
        "pace": (number(fields["simulationSpeed"]), 1),
        "world": (fields["moveWithTransform"] == 1, False),
        "scaling": (fields["scalingMode"], 0),
        "gravity": (curve(start["gravityModifier"]), 0),
        "flips": (number(start["randomizeRotationDirection"]), 0),
    }
    out |= {name: value for name, (value, usual) in given.items() if value != usual}
    if out["turn"] == 0:
        del out["turn"]

    def module(name):
        found = fields[f"{name}Module"]
        return found if found["enabled"] else None

    emits = module("Emission")
    if emits:
        for name, field in (("rate", "rateOverTime"), ("far", "rateOverDistance")):
            if not is_always(curve(emits[field]), 0):
                out[name] = curve(emits[field])
        bursts = [_burst(burst) for burst in emits["m_Bursts"][: emits["m_BurstCount"]]]
        out |= {"bursts": bursts} if bursts else {}
    if module("Shape"):
        out["shape"] = shape(module("Shape"))
    made = {
        "grows": lambda m: curves(m, m["separateAxes"], "curve", ("curve", "y", "z")),
        "spins": lambda m: curves(m, m["separateAxes"], "curve", ("x", "y", "curve")),
        "fades": lambda m: color(m["gradient"]),
        "moves": _velocity,
        "pulls": lambda m: (found := _directions(m)) and found | ({"world": True} if m["inWorldSpace"] else {}),
        "brakes": _brakes,
        "inherits": lambda m: {"share": curve(m["m_Curve"])} | ({"always": True} if m["m_Mode"] == 1 else {}),
        "noise": _noise,
        "sheet": _sheet,
        "spinsBySpeed": lambda m: {
            "turn": curve(m["curve"]),
            "from": number(m["range"]["x"]),
            "to": number(m["range"]["y"]),
        },
    }
    names = {"grows": "Size", "spins": "Rotation", "fades": "Color", "moves": "Velocity", "pulls": "Force"}
    names |= {"brakes": "ClampVelocity", "inherits": "InheritVelocity", "noise": "Noise", "sheet": "UV"}
    names |= {"spinsBySpeed": "RotationBySpeed"}
    for name, make in made.items():
        found = module(names[name])
        value = make(found) if found else None
        if value and not (name == "sheet" and value["across"] * value["down"] == 1):
            out[name] = value
    return out


BIRTH, DEATH = 0, 2


def after(fields):
    """[(reference to another system, about)] for the ones that start at a particle."""
    module = fields["SubModule"]
    out = []
    for sub in module["subEmitters"] if module["enabled"] else ():
        if sub["type"] in (BIRTH, DEATH):
            about = {"dies": True} if sub["type"] == DEATH else {}
            about |= {"takes": sub["properties"]} if sub["properties"] else {}
            likely = number(sub["emitProbability"])
            out.append((sub["emitter"], about | ({"likely": likely} if likely != 1 else {})))
    return out


def longest(made, stops):
    """After how many seconds the last particle is gone. `stops` is when it makes no new ones, or None."""

    def most(value):
        if isinstance(value, dict):
            return max(most(x) for x in value.values())
        if not isinstance(value, list):
            return value
        return max(most(x) for row in value for x in (row[1:] if isinstance(row, list) else [row]))

    if made.get("loops") and stops is None:
        return math.inf
    pace = made.get("pace", 1) or 1
    lasts = most(made.get("delay", 0)) + (0 if made.get("loops") else made["lasts"])
    return (lasts + most(made["life"])) / pace + (stops or 0)
