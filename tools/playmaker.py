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
# Kinds with more parameters in them, which come right after.
ARRAY, GROUP = 12, 40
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
    fields `useVariable`, `name` and `value`. Parameters of rare kinds are None."""
    data, out = state["actionData"], []
    everything = bytes(data.get("byteData") or [])
    names, kinds, places = data["paramName"], data["paramDataType"], data["paramDataPos"]
    sizes = data.get("paramByteDataSize") or [0] * len(names)

    def take(p):
        """A parameter, and which one comes next."""
        kind, place, size = kinds[p], places[p], sizes[p]
        p += 1
        if kind == ARRAY:
            found = []
            for _ in range(data["arrayParamSizes"][place]):
                one, p = take(p)
                found.append(one)
            return found, p
        if kind == GROUP:
            found = {}
            for _ in range(data["customTypeSizes"][place]):
                name = names[p]
                found[name], p = take(p)
            return found, p
        if size:
            return _from_bytes(kind, everything[place : place + size]), p
        rows = data.get(LISTS.get(kind)) or ()
        return (rows[place] if 0 <= place < len(rows) else None), p

    ends = [*data["actionStartIndex"][1:], len(names)]
    for i, (action, p, last) in enumerate(zip(data["actionNames"], data["actionStartIndex"], ends)):
        given = {}
        while p < last:
            name = names[p]
            given[name], p = take(p)
        if data["actionEnabled"][i]:
            out.append((action.split(".")[-1], given))
    return out


def plain(given, name, default=None):
    """The value of a parameter if it isn't a variable."""
    found = given.get(name)
    if isinstance(found, dict) and "useVariable" in found:
        return default if found["useVariable"] else found["value"]
    return default if found is None else found
