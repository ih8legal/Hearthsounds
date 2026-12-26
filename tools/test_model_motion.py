import struct
import unittest

import model_motion as m


def key(time, value, before=0.0, after=0.0):
    return {"time": time, "value": value, "inSlope": before, "outSlope": after}


def part(path, kind, what):
    return {"path": path, "typeID": kind, "attribute": what}


def streamed(count, *moments):
    """Curves like Unity keeps them: at each time, the new factors of some of them."""
    raw = b"".join(
        struct.pack("<fi", time, len(curves)) + b"".join(struct.pack("<i4f", *curve) for curve in curves)
        for time, curves in moments
    )
    return {"data": list(struct.unpack(f"<{len(raw) // 4}I", raw)), "curveCount": count}


NONE_STREAMED = {"data": [], "curveCount": 0}
NONE_SAMPLED = {"m_CurveCount": 0, "m_SampleRate": 1, "m_BeginTime": 0, "m_SampleArray": []}


def animation_fields(bindings, keyed=NONE_STREAMED, sampled=NONE_SAMPLED, still=(), ends=2.0):
    clip = {"m_StreamedClip": keyed, "m_DenseClip": sampled, "m_ConstantClip": {"data": list(still)}}
    muscle = {"m_StartTime": 0.0, "m_StopTime": ends, "m_LoopTime": 1, "m_Clip": {"data": clip}}
    return {"m_MuscleClip": muscle, "m_ClipBindingConstant": {"genericBindings": bindings}}


def animation(*bindings, **more):
    return m.Animation(animation_fields(*bindings, **more))


def clip(begins, length, **more):
    return m.Clip({"m_Start": begins, "m_Duration": length, "m_TimeScale": 1, "m_ClipIn": 0} | more)


def modifier(name, kind, piece=0, **values):
    changes = {"key": name, "entryType": kind} | values
    return {"template": {"m_materialIndex": piece, "m_modifiers": {"m_array": [changes]}}}


class Curves(unittest.TestCase):
    def test_between_two_points_the_slopes_count(self):
        curve = [key(0, 0, after=2), key(1, 1, before=0)]
        self.assertEqual([m.curve_at(curve, t) for t in (-1, 0, 1, 9)], [0, 0, 1, 1])
        self.assertAlmostEqual(m.curve_at(curve, 0.5), 0.5 + 0.25)

    def test_an_endless_slope_is_a_jump(self):
        for after in (float("inf"), 1e9, float("nan")):
            curve = [key(0, 3, after=after), key(1, 5)]
            self.assertEqual([m.curve_at(curve, t) for t in (0.99, 1)], [3, 5])

    def test_a_gradient(self):
        colors = [{"color": dict.fromkeys("rgb", c), "time": t} for c, t in ((1, 1), (0, 0))]
        alphas = [{"alpha": 1, "time": 0.5}]
        self.assertEqual(m.gradient_at({"colorKeys": colors, "alphaKeys": alphas}, 0.25), [0.25, 0.25, 0.25, 1])

    def test_only_the_moments_that_matter_stay(self):
        times = [0, 1, 2, 3, 4]
        rows = [[0, 5], [1, 5], [2, 5], [2.01, 5], [2, 5]]
        self.assertEqual(m.changes(times, rows, 0.1), [[0, 0, 5], [2, 2, 5], [4, 2, 5]])
        self.assertEqual(m.changes(times, [[1, 2], [1.05, 2]], 0.1), [1, 2])
        # What follows from the numbers can matter more than they do.
        self.assertEqual(m.changes([0, 1], [[1], [3]], 0.1, matters=[[7], [7]]), [1])

    def test_the_last_moment_is_just_before_the_end(self):
        times = m.moments(2)
        self.assertEqual((times[0], times[1], len(times)), (0, 1 / m.STEPS, 2 * m.STEPS + 1))
        self.assertTrue(1.99 < times[-1] < 2)


class Animations(unittest.TestCase):
    def test_three_ways_to_keep_a_curve(self):
        hand = m.crc("arm/hand")
        bindings = [part(hand, m.TRANSFORM, m.PLACE), part(0, m.THING, m.crc("m_IsActive")), part(hand, 23, 5)]
        # x goes up by 1 each second until 1, and y is always 4. The rest comes from the other two ways.
        keyed = streamed(
            2, (float("-inf"), [(0, 0, 0, 0, 0), (1, 0, 0, 0, 4)]), (0, [(0, 0, 0, 1, 0)]), (1, [(0, 0, 0, 0, 1)])
        )
        sampled = {"m_CurveCount": 1, "m_SampleRate": 2, "m_BeginTime": 0, "m_SampleArray": [0, 1, 4]}
        found = animation(bindings, keyed, sampled, [1, 9])
        self.assertEqual(found.at(hand, m.TRANSFORM, m.PLACE, 0.75), [0.75, 4, 2.5])
        self.assertEqual(found.at(hand, m.TRANSFORM, m.PLACE, 7), [1, 4, 4])
        self.assertEqual(found.at(0, m.THING, m.crc("m_IsActive"), 1), [1])
        self.assertIsNone(found.at(0, m.TRANSFORM, m.PLACE, 1))
        self.assertEqual(found.paths(), {hand, 0})

    def test_the_numbers_of_a_material(self):
        names = {m.crc(name) & 0x0FFFFFFF: (name, parts) for name, parts in (("_Color", True), ("_Strength", False))}
        color, strength = (m.crc(name) & 0x0FFFFFFF for name in ("_Color", "_Strength"))
        bindings = [
            part(8, 23, color),
            part(8, 23, color | 3 << 28 | 1 << 30),
            part(8, 137, strength),
            part(9, 23, color),
        ]
        found = animation(bindings, still=[0.1, 0.4, 7, 1])
        self.assertEqual(found.material(8, names, 0), {"_Color": {0: 0.1, 3: 0.4}, "_Strength": 7})


class Timelines(unittest.TestCase):
    def test_what_a_material_is_told_while_a_clip_lasts(self):
        line = m.Timeline()
        curve = {"m_Curve": [key(0, 0, after=1), key(1, 1, before=1)]}
        strength = modifier("_Intensity", 1, floatValue={"type": 1, "value": 9, "curve": curve})
        color = modifier("_Color", 0, piece=1, colorValue={"type": 0, "value": dict(zip("rgba", (1, 2, 3, 4)))})
        place = modifier("_MainTex", 4, texturePropertiesValue={"type": 0, "value": dict(zip("xyzw", (5, 6, 7, 8)))})
        texture = modifier("_MainTex", 3)
        line.add("MaterialModifierTrack", "a", 7, [(clip(2, 4), strength, None), (clip(0, 9), color, None)])
        line.add("MaterialModifierTrack", "b", 7, [(clip(0, 9), place, None), (clip(0, 9), texture, None)])
        self.assertEqual(line.numbers(7, 0, 3), {"_Intensity": 0.25, "_MainTex_ST": [5, 6, 7, 8]})
        self.assertEqual(line.numbers(7, 0, 6.5), {"_MainTex_ST": [5, 6, 7, 8]})
        self.assertEqual((line.numbers(7, 1, 3), line.numbers(8, 0, 3)), ({"_Color": [1, 2, 3, 4]}, {}))
        self.assertEqual(line.length, 9)

    def test_the_part_that_comes_again(self):
        line = m.Timeline()
        for name, length in (("Idle", 6), ("BreakOut", 10)):
            line.add("LooperTrack", name, None, [(clip(0, length), {}, None)])
        self.assertEqual((line.idle, line.length), ([0, 6], 10))

    def test_an_animation_can_hold_on_after_its_end(self):
        line = m.Timeline()
        first, second = animation([]), animation([])
        clips = [
            (clip(1, 2, m_TimeScale=0.5, m_ClipIn=3, m_PostExtrapolationMode=1), {}, first),
            (clip(5, 1), {}, second),
        ]
        line.add("AnimationTrack", "a", 4, clips)
        found = {time: line.animation(4, time) for time in (0, 2, 4, 5.5, 7)}
        self.assertEqual(found, {0: None, 2: (first, 3.5), 4: (first, 4), 5.5: (second, 0.5), 7: None})


class Recordings(unittest.TestCase):
    def test_how_fast_it_goes(self):
        fields = {"VertexCount": 1_999, "RecordedFrameCount": 101, "OriginalFrameCount": 601, "OriginalFPS": 60}
        found = m.read_recording(fields | {"AnimationSpeed": 0.5})
        self.assertEqual(found, {"points": 1_999, "frames": 101, "rate": 5, "span": 601 / 6})

    def test_it_never_ends_before_its_last_frame(self):
        fields = {"VertexCount": 5, "RecordedFrameCount": 11, "OriginalFrameCount": 20, "OriginalFPS": 30}
        self.assertEqual(m.read_recording(fields | {"AnimationSpeed": 1})["span"], 11)


if __name__ == "__main__":
    unittest.main()
