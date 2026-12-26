"""Finds out what can be heard when a card is cast in the game, and when each sound begins.

A card's definition names an effect for when it is played. An effect is a prefab with a script of the kind "Spell". Most
have a state machine (see playmaker.py), and the game tells it what to do: "Birth", "Action" or "Death". A "SuperSpell"
also has other effects for its parts, and most have only these:

- start: something around the one who casts it. The rest waits until its Birth is over.
- area: something over one side of the board, or over all of it.
- missile: something that flies to a target.
- impact: something at the target, as soon as the missile is there, or right away without one.
- chain: something between two targets.

Nothing is shown or drawn here. This only follows the machines through time and writes down which clip begins when.
"""

import collections

from playmaker import actions, plain

PARTS = {
    "m_StartInfo": "start",
    "m_FriendlyAreaEffectInfo": "area",
    "m_OpponentAreaEffectInfo": "area",
    "m_GlobalAreaEffectInfo": "area",
    "m_MissileInfo": "missile",
    "m_ImpactInfo": "impact",
    "m_ChainInfo": "chain",
}


class Reading:
    """Reads effects out of one file, as plain data. A reference to something in another file stays one:
    (the inner name of that file, the place there)."""

    def __init__(self, file):
        self.file = file

    def reference(self, found):
        if not found or not found.get("m_PathID"):
            return None
        outside = found["m_FileID"]
        return (self.file.outside[outside - 1].lower() if outside else "", found["m_PathID"])

    def effect(self, root):
        out = {"name": self.file.tree(root)["m_Name"], "parts": {}, "machine": None, "sounds": {}, "wait": 0}
        todo = [root]
        while todo:
            thing = todo.pop(0)
            for script in self.file.parts(thing):
                if isinstance(script.get("fsm"), dict) and thing == root and not out["machine"]:
                    out["machine"] = self.machine(script["fsm"], thing)
                if "m_RandomClips" in script or "m_AudioClip" in script:
                    out["sounds"][thing] = self.sound(script)
                if thing == root:
                    self.parts(script, out)
            for source in self.file.parts(thing, "AudioSource"):
                sound = out["sounds"].setdefault(thing, {"clips": []})
                sound |= {"volume": source["m_Volume"], "awake": bool(source["m_PlayOnAwake"])}
            todo += self.file.children(thing)
        return out

    def parts(self, script, out):
        for field, name in PARTS.items():
            info = script.get(field)
            if isinstance(info, dict) and info.get("m_Enabled") and self.reference(info.get("m_Prefab")):
                part = {"effect": self.reference(info["m_Prefab"])}
                for key, value in info.items():
                    if key in ("m_SpawnDelaySecMin", "m_SpawnDelaySecMax", "m_PathDurationMin", "m_PathDurationMax"):
                        part[key] = value
                out["parts"].setdefault(name, part)
        delay = script.get("m_ActionInfo")
        if isinstance(delay, dict):
            out["wait"] = (delay["m_StartDelayMin"] + delay["m_StartDelayMax"]) / 2

    def sound(self, script):
        clips = [one["m_Clip"] for one in script.get("m_RandomClips") or [] if one.get("m_Clip")]
        clips = clips or [script[key] for key in ("m_AudioClip",) if script.get(key)]
        return {"clips": clips, "loud": (script.get("m_RandomVolumeMin", 1) + script.get("m_RandomVolumeMax", 1)) / 2}

    def machine(self, fields, owner):
        variables = {
            row["name"]: self.value(row.get("value"))
            for rows in fields["variables"].values()
            if isinstance(rows, list)
            for row in rows
            if isinstance(row, dict) and "name" in row
        }
        states = {}
        for state in fields["states"]:
            does = []
            for name, given in actions(state):
                does.append((name, {key: self.parameter(value, owner) for key, value in given.items()}))
            ways = {way["fsmEvent"]["name"]: way["toState"] for way in state["transitions"]}
            states[state["name"]] = {"does": does, "ways": ways}
        ways = {way["fsmEvent"]["name"]: way["toState"] for way in fields["globalTransitions"]}
        return {"start": fields["startState"], "ways": ways, "states": states, "variables": variables}

    def value(self, value):
        if isinstance(value, dict) and set(value) == {"m_FileID", "m_PathID"}:
            return self.reference(value)
        return value

    def parameter(self, value, owner):
        """The value of a parameter, {"variable": name}, or for a thing its place."""
        if isinstance(value, dict):
            if "ownerOption" in value:
                return owner if not value["ownerOption"] else self.parameter(value["gameObject"], owner)
            if "useVariable" in value:
                return {"variable": value["name"]} if value["useVariable"] else self.value(value["value"])
            if "curve" in value:
                keys = value["curve"]["m_Curve"]
                return {"lasts": keys[-1]["time"] if keys else 0}
        return self.value(value)


def read_things(file, places):
    """{place: what is there}, as ("effect", ...), ("sound", ...) or ("clip", its number)."""
    reading, out = Reading(file), {}
    numbers = {place: number for number, place in file.inside.items()}
    for place in places:
        kind = file.kind(place)
        if kind == "AudioClip":
            out[place] = "clip", numbers.get(place)
        elif kind == "GameObject":
            out[place] = "effect", reading.effect(place)
        elif kind == "MonoBehaviour":
            script = file.tree(place)
            if "m_RandomClips" in script or "m_AudioClip" in script:
                out[place] = "sound", reading.sound(script)
            else:
                out[place] = "effect", reading.effect(file.owner(place))
    return out
