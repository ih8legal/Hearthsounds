"""Reads the state machines that run many of the game's effects. They were made with PlayMaker.

A machine is always in one of its states. A state has actions, which all begin as soon as the machine gets there, and
ways to other states. A way is taken when its event comes. The event "FINISHED" comes by itself when all actions are
done, and many actions can send another one as well. "Global" ways can be taken from any state: with them, the game
tells a machine what to do.

An action has parameters. What those are is kept in more lists, one for each kind, or in a row of bytes. A parameter
only says which kind it is, and where it is there. Most can be a variable of the machine instead of a value.
"""

import struct

# Which list has the parameters of a kind, by PlayMaker's number for it.
OBJECT, FLOAT, INT, BOOL, STRING, GAME_OBJECT, OWNER, CURVE, EVENT = 5, 15, 16, 17, 18, 19, 20, 22, 23
LISTS = {
    OBJECT: "unityObjectParams",
    FLOAT: "fsmFloatParams",
    INT: "fsmIntParams",
    BOOL: "fsmBoolParams",
    STRING: "fsmStringParams",
    GAME_OBJECT: "fsmGameObjectParams",
    OWNER: "fsmOwnerDefaultParams",
    CURVE: "animationCurveParams",
    EVENT: "stringParams",
    24: "fsmObjectParams",
    25: "fsmColorParams",
    28: "fsmVector3Params",
    32: "fsmObjectParams",
    33: "fsmObjectParams",
    36: "fsmPropertyParams",
    37: "fsmVector2Params",
}
# Kinds that are always bytes: whole numbers, yes or no, numbers, and choices.
PLAIN = {0: "<i", 1: "<?", 2: "<f", 7: "<i"}
# Kinds that are bytes in older machines: the value, whether it is a variable, and its name.
OLDER = {FLOAT: "<f", INT: "<i", BOOL: "<?", 25: "<4f", 28: "<3f", 37: "<2f"}


def _from_bytes(kind, raw):
    if kind in PLAIN:
        return struct.unpack_from(PLAIN[kind], raw)[0]
    if kind == EVENT:
        return raw.decode()
    if kind in OLDER:
        size = struct.calcsize(OLDER[kind])
        value = struct.unpack_from(OLDER[kind], raw)
        return {
            "useVariable": int(bool(raw[size])),
            "name": raw[size + 1 :].decode(),
            "value": value[0] if len(value) == 1 else dict(zip("rgba" if kind == 25 else "xyz", value)),
        }
    return None


def actions(state):
    """[(the action's name, {parameter: its value})] for what isn't switched off. A value that can be a variable has the
    fields `useVariable`, `name` and `value`. Parameters of rare kinds are left out."""
    data, out = state["actionData"], []
    everything = bytes(data.get("byteData") or [])
    sizes = data.get("paramByteDataSize") or [0] * len(data["paramName"])
    ends = [*data["actionStartIndex"][1:], len(data["paramName"])]
    for i, (name, first, last) in enumerate(zip(data["actionNames"], data["actionStartIndex"], ends)):
        given = {}
        for p in range(first, last):
            kind, place, size = data["paramDataType"][p], data["paramDataPos"][p], sizes[p]
            rows = data.get(LISTS.get(kind)) or ()
            if size:
                given[data["paramName"][p]] = _from_bytes(kind, everything[place : place + size])
            elif 0 <= place < len(rows):
                given[data["paramName"][p]] = rows[place]
        if data["actionEnabled"][i]:
            out.append((name.split(".")[-1], given))
    return out


def plain(given, name, default=None):
    """The value of a parameter if it isn't a variable."""
    found = given.get(name)
    if isinstance(found, dict) and "useVariable" in found:
        return default if found["useVariable"] else found["value"]
    return default if found is None else found
