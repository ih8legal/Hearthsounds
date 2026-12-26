import struct
import unittest

import playmaker as pm


def packed(*parameters):
    """The data of a state with one action. `parameters` are (name, kind, value). A value of bytes is kept as bytes, a
    number stands for how many of the next ones are inside, and anything else goes on a list."""
    data = {"actionNames": ["Some.Name.Act"], "actionEnabled": [1], "actionStartIndex": [0], "paramName": []}
    data |= {"paramDataType": [], "paramDataPos": [], "paramByteDataSize": [], "byteData": []}
    data |= {"arrayParamSizes": [], "customTypeSizes": []}
    for name, kind, value in parameters:
        size = 0
        if isinstance(value, bytes):
            rows, size = data["byteData"], len(value)
        elif kind in (pm.ARRAY, pm.GROUP):
            rows = data["arrayParamSizes" if kind == pm.ARRAY else "customTypeSizes"]
        else:
            rows = data.setdefault(pm.LISTS[kind], [])
        data["paramName"].append(name)
        data["paramDataType"].append(kind)
        data["paramDataPos"].append(len(rows))
        data["paramByteDataSize"].append(size)
        rows.extend(value) if size else rows.append(value)
    return {"actionData": data}


class Parameters(unittest.TestCase):
    def read(self, *parameters):
        [(name, given)] = pm.actions(packed(*parameters))
        self.assertEqual(name, "Act")
        return given

    def test_most_are_on_lists_and_some_are_bytes(self):
        fixed = {"useVariable": 0, "name": "", "value": 0.5}
        given = self.read(
            ("time", pm.FLOAT, fixed),
            ("finishEvent", pm.EVENT, "FINISHED"),
            ("everyFrame", 1, b"\x01"),
            ("delay", 2, struct.pack("<f", 0.25)),
            ("loopType", 7, struct.pack("<i", 2)),
        )
        expected = {"time": fixed, "finishEvent": "FINISHED", "everyFrame": True, "delay": 0.25, "loopType": 2}
        self.assertEqual(given, expected)
        self.assertEqual([pm.plain(given, name, 9) for name in ("time", "delay", "speed")], [0.5, 0.25, 9])

    def test_in_older_machines_more_are_bytes(self):
        given = self.read(
            ("time", pm.FLOAT, struct.pack("<f?", 1.5, False)),
            ("size", 28, struct.pack("<3f?", 1, 2, 3, False)),
            ("volume", pm.FLOAT, struct.pack("<f?", 0, True) + b"Loud"),
            ("finishEvent", pm.EVENT, b"FINISHED"),
        )
        self.assertEqual(given["time"], {"useVariable": 0, "name": "", "value": 1.5})
        self.assertEqual(given["size"]["value"], {"x": 1, "y": 2, "z": 3})
        self.assertEqual(given["volume"], {"useVariable": 1, "name": "Loud", "value": 0})
        self.assertEqual((given["finishEvent"], pm.plain(given, "volume")), ("FINISHED", None))

    def test_some_have_more_parameters_in_them(self):
        given = self.read(
            ("sounds", pm.ARRAY, 2),
            ("", pm.OBJECT, {"m_PathID": 1}),
            ("", pm.OBJECT, {"m_PathID": 2}),
            ("choice", pm.GROUP, 2),
            ("weights", pm.ARRAY, 1),
            ("", 2, struct.pack("<f", 1)),
            ("name", pm.EVENT, "one"),
            ("last", 99, "never seen") if 99 in pm.LISTS else ("last", pm.STRING, "end"),
        )
        self.assertEqual(given["sounds"], [{"m_PathID": 1}, {"m_PathID": 2}])
        self.assertEqual((given["choice"], given["last"]), ({"weights": [1], "name": "one"}, "end"))

    def test_what_is_switched_off_is_left_out(self):
        state = packed(("time", 2, struct.pack("<f", 1)))
        state["actionData"]["actionEnabled"] = [0]
        self.assertEqual(pm.actions(state), [])


if __name__ == "__main__":
    unittest.main()
