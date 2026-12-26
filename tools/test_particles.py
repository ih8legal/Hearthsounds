import math
import unittest

import particles as p
from test_model_motion import key


def const(value):
    return {"minMaxState": p.CONSTANT, "scalar": value, "minScalar": value}


def between(low, high):
    return {"minMaxState": p.TWO_CONSTANTS, "scalar": high, "minScalar": low}


def line(first, last, times=1):
    """Goes straight from one number to another."""
    keys = [key(0, first, after=last - first), key(1, last, before=last - first)]
    return {"minMaxState": p.CURVE, "scalar": times, "minScalar": 1, "maxCurve": {"m_Curve": keys}}


def rgba(*color):
    return dict(zip("rgba", color))


def one_color(*color):
    return {"minMaxState": p.COLOR, "maxColor": rgba(*color), "minColor": rgba(*color)}


def gradient_of(colors, alphas, mode=0):
    """Both are [(time, value), ...], and a color's value is only its red."""
    fields = {"m_NumColorKeys": len(colors), "m_NumAlphaKeys": len(alphas), "m_Mode": mode}
    for i in range(8):
        fields[f"key{i}"] = rgba(colors[i][1] if i < len(colors) else 0, 0, 0, alphas[i][1] if i < len(alphas) else 0)
        fields[f"ctime{i}"] = colors[i][0] * 65535 if i < len(colors) else 0
        fields[f"atime{i}"] = alphas[i][0] * 65535 if i < len(alphas) else 0
    return fields


def xyz(*numbers):
    return dict(zip("xyz", numbers))


OFF = {"enabled": 0}
MODULES = "Emission Shape Size Rotation Color Velocity Force ClampVelocity InheritVelocity Noise UV RotationBySpeed Sub"


def fields(**more):
    """A system that does nothing but be there. Names with "Module" in them are parts of it."""
    start = {"startLifetime": const(2), "startSpeed": const(3), "startSize": const(1), "size3D": 0}
    start |= {"rotation3D": 0, "startRotation": const(0), "startColor": one_color(1, 1, 1, 1), "maxNumParticles": 50}
    start |= {"gravityModifier": const(0), "randomizeRotationDirection": 0}
    usual = {f"{name}Module": OFF for name in MODULES.split()} | {"TrailModule": OFF}
    usual |= {"lengthInSec": 5, "startDelay": const(0), "looping": 0, "prewarm": 0, "simulationSpeed": 1}
    usual |= {"moveWithTransform": 0, "scalingMode": 0, "InitialModule": start | more.pop("start", {})}
    return usual | more


class Numbers(unittest.TestCase):
    def test_the_forms_of_a_number(self):
        self.assertEqual([p.curve(const(1.5)), p.curve(between(1, 2)), p.curve(between(2, 2))], [1.5, [1, 2], 2])
        self.assertEqual(p.curve(line(0, 1, times=4)), [[0, 0], [1, 4]])
        self.assertEqual(p.curve(line(3, 3)), 3)
        both = line(1, 0, times=2) | {"minMaxState": p.TWO_CURVES, "minCurve": line(0, 0)["maxCurve"]}
        self.assertEqual(p.curve(both), [[0, 0, 2], [1, 0, 0]])

    def test_a_curve_keeps_only_the_moments_that_matter(self):
        keys = [key(0, 0, after=0), key(0.5, 1, before=0, after=0), key(1, 1, before=0)]
        found = p.curve(line(0, 1) | {"maxCurve": {"m_Curve": keys}})
        self.assertEqual((found[0], found[-1]), ([0, 0], [1, 1]))
        self.assertTrue([0.5, 1] in found and 5 < len(found) < 14)

    def test_the_forms_of_a_color(self):
        self.assertEqual(p.color(one_color(1, 0.5, 0, 1)), [1, 0.5, 0, 1])
        two = {"minMaxState": p.TWO_COLORS, "maxColor": rgba(1, 1, 1, 1), "minColor": rgba(0, 0, 0, 1)}
        self.assertEqual(p.color(two), [[0, 0, 0, 0, 1, 1, 1, 1, 1]])
        fading = {"minMaxState": p.GRADIENT, "maxGradient": gradient_of([(0, 1)], [(0, 1), (1, 0)])}
        found = p.color(one_color(1, 1, 1, 1) | fading)
        self.assertEqual(found, [[0, 1, 0, 0, 1], [1, 1, 0, 0, 0]])
        self.assertEqual(p.color(one_color(1, 1, 1, 1) | fading | {"minMaxState": p.ANY_COLOR}), {"any": found})

    def test_a_gradient_can_have_steps(self):
        times, at = p.gradient(gradient_of([(0.5, 0), (1, 1)], [(0, 1)], mode=1))
        self.assertEqual([at(time)[0] for time in (0, 0.4, 0.6, 1)], [0, 0, 1, 1])
        self.assertTrue(any(0.5 < time < 0.501 for time in times))


class Systems(unittest.TestCase):
    def test_what_does_nothing_is_left_out(self):
        found = p.system(fields())
        self.assertEqual(found, {"lasts": 5, "life": 2, "speed": 3, "size": 1, "color": [1, 1, 1, 1], "most": 50})

    def test_what_a_system_can_do(self):
        burst = {"time": 0.5, "countCurve": const(7), "cycleCount": 3, "repeatInterval": 0.1, "probability": 0.5}
        emits = {"enabled": 1, "rateOverTime": const(0), "rateOverDistance": const(2), "m_Bursts": [burst] * 2}
        turns = {"enabled": 1, "separateAxes": 1, "x": const(1), "y": const(2), "curve": const(3)}
        moves = xyz(const(0), const(4), const(0)) | {"radial": const(-1), "speedModifier": const(1)}
        moves |= {f"orbital{axis}": const(0) for axis in "XYZ"} | {"enabled": 1, "inWorldSpace": 1}
        found = p.system(
            fields(
                looping=1,
                prewarm=1,
                simulationSpeed=2,
                moveWithTransform=1,
                EmissionModule=emits | {"m_BurstCount": 1},
                RotationModule=turns,
                VelocityModule=moves,
                start={"size3D": 1, "startSizeY": const(2), "startSizeZ": const(3)},
            )
        )
        self.assertEqual([found[name] for name in ("loops", "warm", "pace", "world", "far")], [True, True, 2, True, 2])
        self.assertEqual(found["bursts"], [{"at": 0.5, "count": 7, "times": 3, "every": 0.1, "likely": 0.5}])
        self.assertNotIn("rate", found)
        self.assertEqual((found["spins"], found["size"]), (xyz(1, 2, 3), xyz(1, 2, 3)))
        self.assertEqual(found["moves"], {"y": 4, "out": -1, "world": True})

    def test_a_texture_with_one_picture_needs_no_sheet(self):
        sheet = {"enabled": 1, "tilesX": 1, "tilesY": 1, "frameOverTime": const(0), "startFrame": const(0)}
        sheet |= {"cycles": 1, "animationType": 0, "rowIndex": 0}
        self.assertNotIn("sheet", p.system(fields(UVModule=sheet)))
        found = p.system(fields(UVModule=sheet | {"tilesX": 4, "animationType": 1, "rowMode": 0}))
        self.assertEqual(found["sheet"], {"across": 4, "down": 1, "frame": 0, "row": 0})

    def test_others_that_start_at_a_particle(self):
        subs = [
            {"emitter": "a", "type": p.DEATH, "properties": 3, "emitProbability": 1},
            {"emitter": "b", "type": p.BIRTH, "properties": 0, "emitProbability": 0.5},
            {"emitter": "c", "type": 1, "properties": 0, "emitProbability": 1},
        ]
        found = p.after(fields(SubModule={"enabled": 1, "subEmitters": subs}))
        self.assertEqual(found, [("a", {"dies": True, "takes": 3}), ("b", {"likely": 0.5})])
        self.assertEqual(p.after(fields(SubModule={"enabled": 0, "subEmitters": subs})), [])

    def test_when_the_last_particle_is_gone(self):
        once = {"lasts": 1, "life": [1, 3], "delay": 0.5}
        self.assertEqual(p.longest(once, None), 4.5)
        self.assertEqual(p.longest(once | {"loops": True}, None), math.inf)
        self.assertEqual(p.longest(once | {"loops": True, "pace": 2}, 5), 5 + 3.5 / 2)


if __name__ == "__main__":
    unittest.main()
