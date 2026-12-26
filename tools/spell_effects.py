"""Finds out what can be heard when a card is cast in the game, and when each sound begins.

A card's definition names an effect for when it is played. An effect is a prefab with a script of the kind "Spell". Most
have a state machine (see playmaker.py), and the game tells it what to do: "Birth", "Action" or "Death". A "SuperSpell"
also has other effects for its parts, and most have only these:

- start: something around the one who casts it. The rest waits until its Birth is over. It gets its Death when
  everything is on its way.
- area: something over one side of the board, or over all of it.
- missile: something that flies to a target.
- impact: something at the target, as soon as the missile is there, or right away without one.
- chain: something between two targets.

Nothing is shown or drawn here. This only follows the machines through time and writes down which clip begins when.
"""

import dataclasses
import math

from card_links import number
from game_files import check, unpack
from playmaker import actions
from unity_file import UnityFile

PARTS = {
    "m_StartInfo": "start",
    "m_FriendlyAreaEffectInfo": "area",
    "m_OpponentAreaEffectInfo": "area",
    "m_GlobalAreaEffectInfo": "area",
    "m_MissileInfo": "missile",
    "m_ImpactInfo": "impact",
    "m_ChainInfo": "chain",
}


NUMBERS = {"m_SpawnDelaySecMin", "m_SpawnDelaySecMax", "m_PathDurationMin", "m_PathDurationMax"}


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
                part |= {key: value for key, value in info.items() if key in NUMBERS}
                out["parts"].setdefault(name, part)
        delay = script.get("m_ActionInfo")
        if isinstance(delay, dict):
            out["wait"] = (delay["m_StartDelayMin"] + delay["m_StartDelayMax"]) / 2

    def sound(self, script):
        """The clips that the game chooses from, and how loud they are."""
        clips = [one["m_Clip"] for one in script.get("m_RandomClips") or []] + [script.get("m_AudioClip")]
        loud = (script.get("m_RandomVolumeMin", 1) + script.get("m_RandomVolumeMax", 1)) / 2
        return {"clips": [clip for clip in map(number, clips) if clip], "loud": loud}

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
        if isinstance(value, list):
            return [self.parameter(one, owner) for one in value]
        if not isinstance(value, dict):
            return value
        if "ownerOption" in value:
            return owner if not value["ownerOption"] else self.parameter(value["gameObject"], owner)
        if "useVariable" in value:
            return {"variable": value.get("name")} if value["useVariable"] else self.value(value.get("value"))
        if "curve" in value:
            keys = value["curve"]["m_Curve"]
            return {"lasts": keys[-1]["time"] if keys else 0, "keys": keys}
        if set(value) == {"m_FileID", "m_PathID"}:
            return self.reference(value)
        return {key: self.parameter(one, owner) for key, one in value.items()}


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


def things_in(job):
    """What a file has for the wanted keys, and {number: its key} for the keys that were only numbers."""
    entry, stored, wanted, unity = job
    file, name = UnityFile(check(entry, unpack(stored)), unity), entry[0].rsplit("/", 1)[-1]
    keys = {}
    for key in wanted:
        if isinstance(key, str):
            places = [place for place in file.together.get(key, []) if file.kind(place) == "GameObject"]
            keys |= {key: (name, places[-1])} if places else {}
    places = {key[1] for key in wanted if isinstance(key, tuple)} | {place for _, place in keys.values()}
    return {(name, place): found for place, found in read_things(file, places).items()}, keys


def references(found):
    """All references in the parameters of an action."""
    if isinstance(found, tuple):
        return [found]
    inside = found.values() if isinstance(found, dict) else found if isinstance(found, list) else ()
    return [one for value in inside for one in references(value)]


def needed(effect):
    """The references in an effect that matter for what can be heard."""
    out = [part["effect"] for part in effect["parts"].values()]
    for state in (effect["machine"] or {"states": {}})["states"].values():
        for name, given in state["does"]:
            out += references(given) if "Audio" in name else []
    return out


def load(reader, parts, numbers):
    """Reads the effects with these numbers and what they need to be heard: {key: (kind, what)}, and {number: key}. A
    key is a pair: the name of a file, and a place there."""
    things, roots, todo = {}, {}, set(numbers)
    while todo:
        where = {key: parts.where.get(key) if isinstance(key, str) else key[0] for key in todo}
        new = {}
        for _, (found, keys) in reader.many("Effects", todo, where, things_in):
            new |= found
            roots |= keys
        things |= new
        todo = set()
        for (name, _), (kind, found) in new.items():
            for inner, place in needed(found) if kind == "effect" else ():
                key = (parts.beside(name, inner) if inner else name, place)
                if key[0] and key not in things:
                    todo.add(key)
    return things, roots


def clips_of(things):
    """The numbers of all clips that could be heard."""
    out = set()
    for kind, found in things.values():
        if kind == "clip":
            out.add(found)
        else:
            for sound in [found] if kind == "sound" else found["sounds"].values():
                out |= set(sound["clips"])
    return out - {None}


LONGEST = 10  # Seconds. What begins later isn't part of a cast any more.
MOST_STATES = 30  # Some machines go in circles.
# An effect at the caster often takes long to begin, because the game already shows it while someone aims.
AIMS = 1.5
# What an effect does first if nobody tells it.
FIRST = ("Birth", "Idle", "Action", "Death")
UNKNOWN = 1  # How many seconds something takes that only the game can tell.
# What makes a thing silent, with the seconds that it takes.
SILENCES = {"AudioStopAction": "", "AudioVolumeFadeAction": "m_FadeTime", "AudioLoopingEndAction": "m_FadeOutTime"}


@dataclasses.dataclass
class Heard:
    """A sound: when it begins, the clips that the game chooses from, how loud it is, and when it is over if that is
    before its end. `source` is the thing that plays it, if that can be told to stop."""

    at: float
    clips: list
    volume: float
    source: tuple = None
    ends: float = math.inf


def middle(part, what):
    return (part.get(f"{what}Min", 0) + part.get(f"{what}Max", 0)) / 2


class Cast:
    """Plays an effect without showing it. `heard` has what can be heard then."""

    def __init__(self, things, beside, lengths=None):
        """`things` has what read_things found: {(name of the file, place): (kind, what)}. `beside` gives the name of
        the file with an inner name that another file refers to. `lengths` has the seconds that clips last."""
        self.things, self.beside, self.lengths = things, beside, lengths or {}
        self.heard, self.guessed = [], []

    def find(self, name, reference):
        """What a reference in a file is for: (its key, its kind, what it is)."""
        inner, place = reference
        key = (self.beside(name, inner) if inner else name, place)
        return (key, *self.things.get(key, (None, None)))

    def play(self, key, at):
        """Plays an effect with all of its parts."""
        kind, effect = self.things.get(key, (None, None))
        if kind != "effect":
            return
        parts = effect["parts"]
        found = {what: self.find(key[0], part["effect"])[0] for what, part in parts.items()}
        begins, told = at, {}
        if "start" in found:
            told = self.run(found["start"], "Birth", at)
            begins = min(self.over(told, at), at + AIMS)
        begins += effect["wait"]
        self.run(key, self.guess(key), begins)
        if "area" in found:
            self.play(found["area"], begins + middle(parts["area"], "m_SpawnDelaySec"))
        arrives, leaves = begins, None
        if "missile" in found:
            appears, before = begins + middle(parts["missile"], "m_SpawnDelaySec"), len(self.heard)
            leaves = self.over(self.run(found["missile"], "Birth", appears), appears)
            arrives = leaves + middle(parts["missile"], "m_PathDuration")
            self.heard[before:] = [one for one in self.heard[before:] if one.at < arrives]
            self.run(found["missile"], "Death", arrives)
        if "start" in found:
            acts = told if "Action" in told else self.run(found["start"], "Action", begins)
            self.run(found["start"], "Death", acts.get("End", begins) if leaves is None else leaves)
        if "impact" in found:
            self.play(found["impact"], arrives + middle(parts["impact"], "m_SpawnDelaySec"))
        if "chain" in found:
            self.play(found["chain"], begins)

    def ways(self, key):
        kind, effect = self.things.get(key, (None, None))
        return effect["machine"]["ways"] if kind == "effect" and effect["machine"] else {}

    def guess(self, key):
        return next((event for event in FIRST if event in self.ways(key)), None)

    @staticmethod
    def over(told, at):
        """When the first thing is over that a machine was told to do."""
        return next(iter(list(told.values())[1:]), at)

    def run(self, key, event, at):
        """Tells the machine of an effect what to do. It goes on by itself from there. Gives {what it does: when it begins},
        in order, for what it could also be told. "End" is when it stops."""
        ways = self.ways(key)
        if event not in ways:
            return {}
        machine = self.things[key][1]["machine"]
        named = {state: name for name, state in ways.items()}
        state, now, told = ways[event], at, {}
        for _ in range(MOST_STATES):
            if state not in machine["states"] or now - at > LONGEST:
                break
            if state in named:
                told.setdefault(named[state], now)
            self.entered(now)
            does, onward = machine["states"][state]["does"], machine["states"][state]["ways"]
            for name, given in does:
                self.hear(key, name, given, machine["variables"], now)
            ends = self.ends(key, does, machine["variables"])
            ends = [(lasts, onward[event], sure) for lasts, event, sure in ends if event in onward]
            if not ends:
                break
            lasts, state, sure = min(ends)
            if not sure:
                self.guessed.append((key, state))
            now += lasts
        return told | {"End": now}

    def entered(self, now):
        """A machine has come to another state."""

    def ends(self, key, does, variables):
        """[(after how many seconds, the event that comes then, whether that is certain)] for the actions of a state."""
        out, last = [], (0, True)
        for name, given in does:
            lasts, sure = self.lasts(key, name, given, variables)
            if lasts is None:
                last = None
                continue
            out.append((lasts, given.get("finishEvent") or given.get("m_FinishedEvent") or "", sure))
            last = last and max(last, (lasts, sure))
        return out + ([(last[0], "FINISHED", last[1])] if last else [])

    def lasts(self, key, name, given, variables):
        """After how many seconds an action is done, or None for never, and whether that is certain."""

        def seconds(*names):
            value = next((given[n] for n in names if given.get(n) is not None), 0)
            if isinstance(value, dict):
                value = value.get("lasts", variables.get(value.get("variable"), 0))
            return value if isinstance(value, (int, float)) else 0

        if given.get("everyFrame") or given.get("m_EveryFrame"):
            return None, True
        if name == "Wait":
            return seconds("time"), True
        if name == "RandomWaitAction":
            return (seconds("m_MinTime", "m_Min") + seconds("m_MaxTime", "m_Max")) / 2, True
        if name.startswith(("AnimateFloat", "AnimateColor", "CurveFloat")):
            return seconds("time") or seconds("animCurve", "curveR", "floatCurve"), True
        if name.startswith("iTween"):
            return (None if given.get("loopType") else seconds("delay") + seconds("time")), True
        if name in ("EaseFloat", "EaseColor", "ColorInterpolate", "FloatInterpolate"):
            return seconds("delay") + seconds("time"), True
        if name == "SpellFinishAction":
            return seconds("m_Delay"), True
        if name == "AudioPlaythroughAction":
            _, clips, _ = self.sound(key, given, variables)
            known = [self.lengths[clip] for clip in clips if clip in self.lengths]
            return (max(known) if known else UNKNOWN), bool(known)
        if "Playthrough" in name or name in ("PlayAnimation", "TimelinePlay"):
            return UNKNOWN, False
        return 0, True

    def hear(self, key, name, given, variables, now):
        source = (key[0], self.speaker(given)) if "m_GameObject" in given else None
        if name in SILENCES and not given.get("m_TargetVolume"):
            for one in self.heard:
                if source and one.source == source and one.at <= now:
                    one.ends = min(one.ends, now + (given.get(SILENCES[name]) or 0))
        elif "Audio" in name and not name.startswith(("AudioStop", "AudioVolume", "AudioSet", "AudioLoopingEnd")):
            waits, clips, volume = self.sound(key, given, variables)
            if clips and volume:
                self.heard.append(Heard(round(now + waits, 3), clips, round(min(volume, 1), 3), source))

    @staticmethod
    def speaker(given):
        """The thing that an action wants to be heard from."""
        thing = given.get("m_GameObject") or given.get("m_DefaultSource")
        return thing[1] if isinstance(thing, tuple) else thing if isinstance(thing, int) else None

    def sound(self, key, given, variables):
        """What an action plays: (after how many seconds, [clips to choose from], how loud)."""

        def number(what, default):
            value = given.get(what, default)
            if isinstance(value, dict):
                value = variables.get(value.get("variable"), default)
            return value if isinstance(value, (int, float)) else default

        volume, clips = 1, []
        for field in ("m_OneShotClip", "m_OneShotSound", "m_Sound", "m_DefaultSound"):
            if isinstance(given.get(field), tuple) and not clips:
                clips, volume = self.clips(key[0], given[field])
        if not clips:
            sound = self.things[key][1]["sounds"].get(self.speaker(given))
            if sound:
                clips, volume = sound["clips"], sound.get("loud", 1) * sound.get("volume", 1)
        for one in given.values():
            if isinstance(one, list) and not clips:
                found = [self.clips(key[0], ref) for ref in one if isinstance(ref, tuple)]
                clips = [clip for some, _ in found for clip in some]
        volume *= number("m_Volume", 1) * number("m_VolumeScale", 1) * number("m_TargetVolume", 1)
        if "m_MaxVolume" in given:
            volume *= (number("m_MinVolume", 1) + number("m_MaxVolume", 1)) / 2
        return number("m_Delay", 0), clips, volume

    def clips(self, name, reference):
        """The clips that a sound can be, and how loud it is."""
        _, kind, found = self.find(name, reference)
        if kind == "clip":
            return [found] if found else [], 1
        if kind == "sound":
            return found["clips"], found.get("loud", 1)
        return [], 1


def cast(things, key, beside, lengths):
    """[[clip, seconds, volume]] for what is heard when an effect is played. If a sound is over before its clip is, the
    seconds that it lasts come after that. Of several clips the game picks one at random, and this the first one."""
    play = Cast(things, beside, lengths)
    play.play(key, 0)
    heard = {}
    for one in sorted(play.heard, key=lambda one: one.at):
        known = heard.setdefault(one.clips[0], one)
        if known.at == one.at:  # Two parts of an effect can play the same at once.
            known.volume, known.ends = max(known.volume, one.volume), max(known.ends, one.ends)
    first, out = min((one.at for one in heard.values()), default=0), []
    for clip, one in heard.items():
        lasts = round(one.ends - one.at, 3) if one.ends < one.at + lengths.get(clip, 0) else None
        out.append([clip, round(one.at - first, 3), one.volume, *([lasts] if lasts is not None else [])])
    return [row for row in out if len(row) < 4 or row[3] > 0]
