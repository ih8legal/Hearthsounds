import struct
import unittest

import mesh_points as m


def channels(used):
    """`used` is {number of the channel: (offset, kind, how many)}."""
    rows = [used.get(i, (0, 0, 0)) for i in range(14)]
    return [{"stream": 0, "offset": at, "format": kind, "dimension": many} for at, kind, many in rows]


def triangle(weights=((1, 0), (0.25, 0.75), (0, 1)), holders=((0, 1), (0, 1), (0, 2))):
    """A mesh with three points, and its data. Each point has a place, two weights and the two bones for them."""
    places = [(0, 0, 0), (2, 0, 0), (0, 4, 0)]
    raw = b"".join(struct.pack("<3f2f2I", *place, *much, *own) for place, much, own in zip(places, weights, holders))
    layout = channels({m.PLACE: (0, 0, 3), m.WEIGHTS: (12, 0, 2), m.HOLDERS: (20, 10, 2)})
    return {"m_MeshCompression": 0, "m_VertexData": {"m_VertexCount": 3, "m_Channels": layout}}, raw


class Points(unittest.TestCase):
    def test_what_each_point_has(self):
        tree, raw = triangle()
        self.assertEqual(m.columns(tree, raw, m.PLACE), [(0, 0, 0), (2, 0, 0), (0, 4, 0)])
        self.assertEqual(m.columns(tree, raw, m.HOLDERS), [(0, 1), (0, 1), (0, 2)])
        self.assertIsNone(m.columns(tree, raw, m.NORMAL))

    def test_what_each_bone_holds(self):
        self.assertEqual(
            m.held(*triangle()),
            {0: ([1, 0, 0], [1, 0, 0]), 1: ([2, 0, 0], [0, 0, 0]), 2: ([0, 4, 0], [0, 0, 0])},
        )

    def test_points_are_everywhere_on_a_mesh(self):
        places = [(0, 0, 0), (1, 0, 0), (0, 0, 1), (9, 9, 9)]
        found = m.scattered(places, None, [0, 1, 2, 3, 3, 3], 50)
        self.assertEqual(len(found), 50)
        self.assertTrue(all(x >= 0 and z >= 0 and x + z <= 1 and y == 0 for x, y, z, *_ in found))
        self.assertEqual({tuple(face) for *_, a, b, c in found for face in [(a, b, c)]}, {(0, -1, 0)})
        self.assertEqual(found, m.scattered(places, None, [0, 1, 2, 3, 3, 3], 50))
        faced = m.scattered(places, [(0, 2, 0)] * 4, [0, 1, 2], 3)
        self.assertEqual([row[3:] for row in faced], [[0, 1, 0]] * 3)
        self.assertEqual(m.scattered(places, None, [3, 3, 3], 5), [])

    def test_corners_have_two_or_four_bytes(self):
        self.assertEqual(m.corners_of({"m_IndexFormat": 0, "m_IndexBuffer": struct.pack("<3H", 1, 2, 3)}), [1, 2, 3])
        self.assertEqual(
            m.corners_of({"m_IndexFormat": 1, "m_IndexBuffer": [*struct.pack("<2I", 70000, 1)]}), [70000, 1]
        )


if __name__ == "__main__":
    unittest.main()
