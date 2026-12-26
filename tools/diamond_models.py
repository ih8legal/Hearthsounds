#!/usr/bin/env python3
"""List how the current Hearthstone version draws the models on diamond cards, and where Blizzard's server keeps them.

    pip install UnityPy==1.25.4
    python3 tools/diamond_models.py --out diamonds.json

A diamond card has no art. Instead there is a small scene in its opening, with a figure that moves and reaches over the
frame. The game draws that scene into a square picture, and the picture on a mesh in the card's frame. Like
game_frames.py, this reads the game's own files and saves none of their pictures or models:

- cards: for each collectible card its model. Reprints share one.
- models: see below.
- meshes: like in game_frames.py, but "points" is [piece, start, size, how many], and what the app needs of the points
  is [start, size of a number, bytes until the next point]: "at", "uv", "uv2", "tint" (their colors), and "number",
  whose first number says which point of the recording it is, as a share of all points.
- textures, pieces, files, servers: like in game_frames.py.

A model has:

- length: how many seconds it takes until everything has happened.
- idle: [from, to]. This part of it usually comes again when it is over. If there is none, everything repeats.
- view: the part of the scene that the picture shows, as [middle, middle, size]. The scene is seen from the front.
- clear: what the picture is filled with before the scene is painted, if it isn't black. It is see-through there, but
  this color still gets into the edges and glows over it, because the game lays the picture on the card as if its colors
  weren't mixed yet: color * alpha + what is there * (1 - alpha).
- backdrop: the texture with what is behind the scene. Without one, the scene covers everything there.
- plane, wall: the meshes for the picture and for what is behind it, if they aren't the ones of the card's frame.
- recordings: how the points of meshes move, see model_motion.read_recording. Each also has its texture.
- things: what to paint, the first one first.

A thing has:

- mesh, piece, and maybe a recording
- at: 12 numbers like in card_frames.py
- paint: see model_paints.py.
- blend: how it goes over what is there, with Unity's numbers: [source, destination, the same for alpha]. If there is
  none, it replaces it.
- cull: 0 if both sides of the mesh can be seen, 1 for only the back, and nothing for only the front.
- flat: it can't hide what is painted later.
- when: [[from, to], ...] if it isn't always there.
- every: its "at" has a time of its own, which starts again after so many seconds.

Any list of numbers in "at" and "paint" can also be a list of moments, [[second, number, ...], ...]. In between them the
numbers go straight from one to the next.

Not here: the sparks, smoke and leaves that the game makes out of particles, and the heroes that have a scene.
"""

import argparse
import collections
import json
import math
import pathlib
import sys
import traceback

from card_frames import NOWHERE, matrix, rounded
from card_frames import times as put_in
from card_links import number, read_tables
from game_files import Game, check, unpack
from game_parts import UV, UV2, UV3, Lists, Parts
from mesh_points import HOLDERS, NORMAL, WEIGHTS, columns, corners_of
from model_machine import read_machine
from model_motion import (
    DEGREES,
    PLACE,
    SIZE,
    THING,
    TRANSFORM,
    TURN,
    Animation,
    Clip,
    Timeline,
    changes,
    crc,
    moments,
    read_recording,
)
from model_paints import is_known, paint
from unity_file import Reader, UnityFile

MODEL = "m_DiamondModel"
FIELDS = {
    "clear": "m_DiamondPlaneRTT_CearColor",
    "plane": "m_DiamondPlaneRTT_Hand",
    "wall": "m_DiamondBackground_Hand",
    "backdrop": "m_DiamondPortraitTexturePath",
}
SCENE = "PortraitScene"  # what heroes have
# The camera that takes the picture: where it looks at, and how much it sees. From drawing all models with the frame.
VIEW = [-0.005, 0.11, 2.575]
QUEUES = {"Background": 1000, "Geometry": 2000, "AlphaTest": 2450, "Transparent": 3000, "Overlay": 4000}
OTHER_PASSES = ("ShadowCaster", "Glow", "Depth", "Motion")
OPAQUE, SRC_ALPHA = [1, 0, 1, 0], 5
FRONT_ONLY = 2
POINTS = {"at": 0, "uv": UV}  # what the app needs to know of every mesh, with Unity's numbers for that
BEHIND = {"at": 0, "uv": UV3, "uv2": UV2}  # and of the one behind the scene, see game_frames.py
COLORS = 3
BONES = {"weights": WEIGHTS, "holders": HOLDERS}  # how much each bone moves a point, and which ones these are
MIDDLE = 128 / 255  # what the second number is where the first one says which point of the recording it is
TOLERANCES = {"part": 0.0004, "fade": 0.002, "size": 0.002, "move": 0.0005, "turn": 0.002, "push": 0.002, "by": 0.0002}
TOLERANCE = 0.004  # for colors and everything else
ONE_PIXEL = VIEW[2] / 1024
MOST_STRETCH = 0.03
UNDER_THE_NAME = 0.5, 0.01  # The place on the picture that the frame's own mesh leaves out, to the right and up.


def models_in(job):
    """The fields for diamond cards from the cards' definitions."""
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if number(tree.get(MODEL)):
                out[n] = {name: tree.get(field) for name, field in FIELDS.items()} | {"model": number(tree[MODEL])}
    return out


def turned(degrees):
    """A turn by three angles as a quaternion. Unity turns around z first, then x, then y."""
    x, y, z = (math.radians(angle) / 2 for angle in degrees)
    (sx, cx), (sy, cy), (sz, cz) = ((math.sin(a), math.cos(a)) for a in (x, y, z))
    return [
        cy * sx * cz + sy * cx * sz,
        sy * cx * cz - cy * sx * sz,
        cy * cx * sz - sy * sx * cz,
        cy * cx * cz + sy * sx * sz,
    ]


def unit(turn):
    length = math.hypot(*turn) or 1
    return [q / length for q in turn]


def conjugate(turn):
    x, y, z, w = unit(turn)
    return [-x, -y, -z, w]


def multiplied(a, b):
    """Two turns as quaternions, the second one first."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return [
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ]


def rotated(turn, place):
    return multiplied(multiplied(turn, [*place, 0]), conjugate(turn))[:3]


def posed(animation, path, time):
    """The place, turn and size that an animation gives a thing now. Each is None if it doesn't change it."""
    degrees = animation.at(path, TRANSFORM, DEGREES, time)
    turn = animation.at(path, TRANSFORM, TURN, time) or (turned(degrees) if degrees else None)
    return animation.at(path, TRANSFORM, PLACE, time), turn, animation.at(path, TRANSFORM, SIZE, time)


class Node:
    """A thing of a model's prefab, with what is on it."""

    def __init__(self, name, above, path, active):
        self.name, self.above, self.path, self.active = name, above, path, active
        self.at = None  # its place, turn and size
        self.mesh, self.drawn, self.order, self.materials = None, False, 0, []
        self.bones = []
        self.recording = self.controller = self.director = self.machine = None
        self.animates = False  # whether its controller starts on its own


class Scene:
    """A model's prefab, and everything that changes in it."""

    def __init__(self, parts, thing):
        self.parts, self.file = parts, thing[0]
        self.nodes, self._by_place, self._paths = [], {}, {}
        self._walk(thing[1], None, "")
        self.timeline = Timeline()
        self.free = {}  # the animations that things play on their own
        for node in self.nodes:
            if node.director and self._is_on(node):
                self._read_timeline(node.director)
        for i, node in enumerate(self.nodes):
            if node.machine and self._is_on(node):
                self._read_machine(i)
        for i, node in enumerate(self.nodes):
            if node.animates and i not in self.timeline.animations and self._is_on(node):
                animation = self._animation(i)
                if animation:
                    self.free[i] = animation

    def _walk(self, place, above, path):
        file = self.parts.file(self.file)
        fields = file.tree(place)
        node = self._node(fields["m_Name"], above, path, bool(fields["m_IsActive"]))
        here = len(self.nodes)
        self.nodes.append(node)
        below = []
        for component in (c["component"]["m_PathID"] for c in fields["m_Component"]):
            kind = file.kind(component)
            self._by_place[component] = here
            if kind in ("Transform", "RectTransform"):
                tree = file.tree(component)
                node.at = [[*tree[f"m_Local{field}"].values()] for field in ("Position", "Rotation", "Scale")]
                below = [file.owner(child["m_PathID"]) for child in tree["m_Children"]]
            elif kind in ("MeshFilter", "MeshRenderer", "SkinnedMeshRenderer"):
                tree = file.tree(component)
                if "m_Mesh" in tree:
                    node.mesh = self.parts.follow(self.file, tree["m_Mesh"])
                if kind != "MeshFilter":
                    node.drawn, node.order = bool(tree["m_Enabled"]), tree["m_SortingOrder"]
                    node.materials = [self.parts.follow(self.file, m) for m in tree["m_Materials"]]
            elif kind == "MonoBehaviour":
                tree = file.tree(component)
                if "AnimationTexture" in tree:
                    node.recording = tree
                elif "fsm" in tree and tree["m_Enabled"]:
                    node.machine = tree["fsm"]
            elif kind == "Animator":
                tree = file.tree(component)
                node.controller = self.parts.follow(self.file, tree["m_Controller"])
                node.animates = bool(node.controller and tree["m_Enabled"])
            elif kind == "PlayableDirector":
                tree = file.tree(component)
                node.director = tree if tree["m_Enabled"] else None
            self._component(node, kind, component)
        self._by_place[place] = here
        for child in below:
            name = file.tree(child)["m_Name"]
            self._walk(child, here, f"{path}/{name}" if path else name)

    def _node(self, *about):
        return Node(*about)

    def _component(self, node, kind, place):
        """Reads what models don't have but other scenes do."""

    def _is_on(self, node):
        while node:
            if not node.active:
                return False
            node = self.nodes[node.above] if node.above is not None else None
        return True

    def _read_timeline(self, director, begins=0):
        asset = self.parts.follow(self.file, director["m_PlayableAsset"])
        if not asset:
            return
        bound = {
            self.parts.follow(self.file, b["key"]): self._by_place.get(b["value"]["m_PathID"])
            for b in director["m_SceneBindings"]
            if not b["value"]["m_FileID"]
        }

        def read(reference):
            track = self.parts.follow(asset[0], reference)
            tree = self.parts.tree(track) if track else None
            if not tree or tree.get("m_Muted"):
                return
            about = self.parts.follow(track[0], tree["m_Script"])
            script = self.parts.tree(about)["m_ClassName"] if about else None
            clips = []
            for clip in tree.get("m_Clips", []):
                played = self.parts.follow(track[0], clip["m_Asset"])
                fields = self.parts.tree(played) if played else {}
                animation = self.parts.follow(played[0], fields["m_Clip"]) if fields.get("m_Clip") else None
                clip = Clip(clip | {"m_Start": begins + clip["m_Start"]})
                clips.append((clip, fields, animation and Animation(self.parts.tree(animation))))
            own = tree.get("m_InfiniteClip") or tree.get("m_AnimClip")
            own = self.parts.follow(track[0], own) if own else None
            if own:  # A track can also have been recorded without any clips.
                animation = Animation(self.parts.tree(own))
                all_of_it = {"m_Start": begins, "m_Duration": animation.ends, "m_TimeScale": 1, "m_ClipIn": 0}
                clips.append((Clip(all_of_it | {"m_PostExtrapolationMode": 1}), {}, animation))
            self._track(script, tree, bound.get(track), clips, director)
            for child in tree.get("m_Children", []):
                read(child)

        for track in self.parts.tree(asset)["m_Tracks"]:
            read(track)

    def _track(self, script, tree, thing, clips, director):
        """Adds a track of a timeline: the class of its script, its fields, what it is for, and its clips."""
        self.timeline.add(script, tree["m_Name"], thing, clips)

    def _read_machine(self, i):
        def thing(meant):
            """The number of the thing that an action is for."""
            if meant and meant["ownerOption"]:
                found = meant["gameObject"]["value"]
                return None if found["m_FileID"] else self._by_place.get(found["m_PathID"])
            return i if meant else None

        recordings = {n: node.recording for n, node in enumerate(self.nodes) if node.recording and self._is_on(node)}
        read_machine(self.nodes[i].machine, thing, recordings, self._animation, self.timeline)

    def _animation(self, i, state=None, number=None):
        """What the animator on a thing plays in its state with this name or number, or else first."""
        controller = self.nodes[i].controller
        if not controller:
            return None
        tree = self.parts.tree(controller)
        clips = tree.get("m_AnimationClips") or []
        machine = (tree.get("m_Controller") or {}).get("m_StateMachineArray") or []
        which = 0
        if machine:
            states, first = machine[0]["data"]["m_StateConstantArray"], machine[0]["data"]["m_DefaultState"]
            if number is not None:
                first = number
            elif state:
                names = [one["data"]["m_NameID"] for one in states]
                first = names.index(crc(state)) if crc(state) in names else len(states)
            blends = states[first]["data"]["m_BlendTreeConstantArray"] if first < len(states) else []
            nodes = blends[0]["data"]["m_NodeArray"] if blends else []
            if not nodes:
                return None  # It does nothing in that state.
            which = min(nodes[0]["data"]["m_ClipID"], len(clips) - 1)
        found = self.parts.follow(controller[0], clips[which]) if clips else None
        return Animation(self.parts.tree(found)) if found else None

    def playing(self, i, time):
        """[(animation, its time, what it calls this thing)] for everything that can change a thing now."""
        out, node = [], i
        while node is not None:
            now = self.timeline.animation(node, time)
            if now is None and node in self.free:
                free = self.free[node]
                now = free, free.begins + time % ((free.ends - free.begins) or 1)
            if now:
                own = self.nodes[node].path
                out.append((*now, crc(self.nodes[i].path[len(own) + 1 if own else 0 :] if node != i else "")))
            node = self.nodes[node].above
        return out

    def at(self, i, time):
        """The matrix of a thing's place. The root's own place doesn't count, because the game puts it somewhere else."""
        node = self.nodes[i]
        if node.above is None:
            return NOWHERE
        place, turn, size = node.at
        for animation, now, path in self.playing(i, time):
            place, turn, size = (x or y for x, y in zip(posed(animation, path, now), (place, turn, size)))
            if path == crc("") and i in self.timeline.animations and i not in self.timeline.placed:
                # A timeline has these begin where the thing is without them.
                first_place, first_turn, _ = posed(animation, path, animation.begins)
                back = conjugate(first_turn) if first_turn else [0, 0, 0, 1]
                place = rotated(back, [a - b for a, b in zip(place, first_place)]) if first_place else place
                turn = multiplied(back, turn) if first_turn else turn
        return put_in(self.at(node.above, time), matrix(place, unit(turn), size))

    def shows(self, i, time):
        while i is not None:
            on = self.nodes[i].active
            if i in self.timeline.shows:
                on = any(begins <= time < ends for begins, ends in self.timeline.shows[i])
            for animation, now, path in self.playing(i, time):
                value = animation.at(path, THING, crc("m_IsActive"), now)
                on = value[0] > 0.5 if value else on
            if not on:
                return False
            i = self.nodes[i].above
        return True

    def every(self, i):
        """How long it takes until a thing that isn't in the timeline has done everything, or None."""
        lengths = {None}
        while i is not None:
            if i in self.timeline.animations:
                return None
            if i in self.free:
                lengths.add(self.free[i].ends - self.free[i].begins)
            i = self.nodes[i].above
        return max((n for n in lengths if n), default=None)

    def material(self, i, piece, material, time):
        """The numbers of a material that are different now."""
        names = {crc(name) & 0x0FFFFFFF: (name, parts) for name, parts in material["names"].items()}
        now = {}
        for animation, inside, path in self.playing(i, time):
            now |= animation.material(path, names, inside)
        return now | self.timeline.numbers(i, piece, time)


class Materials:
    """The materials of models, with everything that model_paints.py asks for."""

    def __init__(self, parts):
        self._parts, self._known, self._shaders = parts, {}, {}

    def __getitem__(self, thing):
        if thing not in self._known:
            tree = self._parts.tree(thing)
            saved, program = tree["m_SavedProperties"], self._parts.follow(thing[0], tree["m_Shader"])
            if not program:
                raise ValueError(f"the material {tree['m_Name']} has no program")
            shader = self._shader(program)
            # A material still has the numbers for programs that it had before.
            known, slots = shader["empty"], {}
            for name, slot in saved["m_TexEnvs"]:
                found = name in known and self._parts.follow(thing[0], slot["m_Texture"])
                if found:
                    slots[name] = (found, [*slot["m_Scale"].values()], [*slot["m_Offset"].values()])
            floats = {name: number for name, number in saved["m_Floats"] if name in known}
            colors = {name: [*color.values()] for name, color in saved["m_Colors"] if name in known}
            # An animation can also change what only the program has a number for.
            usual = {name: isinstance(value, list) for name, value in shader["defaults"].items()}

            def follow(reference):
                return self._parts.follow(thing[0], {"m_FileID": reference[0], "m_PathID": reference[1]})

            self._known[thing] = {
                **shader,
                "tree": tree,
                "keywords": set(tree.get("m_ValidKeywords") or []),
                "queue": tree["m_CustomRenderQueue"] if tree["m_CustomRenderQueue"] > 0 else shader["queue"],
                "floats": floats,
                "colors": colors,
                "textures": slots,
                # Whether each has one number or several that belong together
                "names": usual
                | dict.fromkeys(floats, False)
                | dict.fromkeys([*colors, *(f"{slot}_ST" for slot in slots)], True),
                "follow": follow,
            }
        return self._known[thing]

    def _shader(self, thing):
        if thing not in self._shaders:
            form = self._parts.tree(thing)["m_ParsedForm"]
            first = form["m_SubShaders"][0]
            tags = first["m_Tags"]
            tags = dict(tags["tags"] if isinstance(tags, dict) else tags)
            queue, _, more = tags.get("QUEUE", tags.get("Queue", "Geometry")).partition("+")
            queue, _, less = queue.partition("-")
            defaults, empty = {}, {}
            for prop in form["m_PropInfo"]["m_Props"]:
                values = [prop[f"m_DefValue[{i}]"] for i in range(4)]
                defaults[prop["m_Name"]] = values if prop["m_Type"] in (0, 1) else values[0]
                empty[prop["m_Name"]] = prop["m_DefTexture"]["m_DefaultName"]
            # Other passes are for shadows, for the glow around bright things and the like.
            passes = [p["m_State"] for p in first["m_Passes"] if not p.get("m_Type")]
            state = next(s for s in passes if not str(s.get("m_Name")).startswith(OTHER_PASSES))
            blend = state["rtBlend0"]
            self._shaders[thing] = {
                "shader": form["m_Name"],
                "queue": QUEUES.get(queue, 2000) + int(more or 0) - int(less or 0),
                "defaults": {name: value for name, value in defaults.items() if not empty[name]},
                "empty": empty,
                "blend": [blend[f] for f in ("srcBlend", "destBlend", "srcBlendAlpha", "destBlendAlpha")],
                "cull": state["culling"],
                "writes": state["zWrite"],
            }
        return self._shaders[thing]


def setting(material, state):
    """A number of a shader's state. The shader has it, or says which number of the material it is."""
    name = state.get("name")
    if name and name != "<noninit>":
        return round(material["floats"].get(name, material["defaults"].get(name, state["val"])))
    return round(state["val"])


def moving(made, times):
    """What `made` has for each of these times, as one: its numbers can be lists of moments then. The rest never
    changes. If there is only one, nothing does."""

    def merged(value, path):
        if path[-1:] == ("look",):  # Two cards change something in there. That hardly shows.
            return value
        if isinstance(value, dict):
            return {key: merged(inner, (*path, key)) for key, inner in value.items()}
        if not (isinstance(value, list) and all(isinstance(x, (int, float)) for x in value)):
            return value
        rows = []
        for now in made:
            for key in path:
                now = now[key]
            rows.append(now)
        return shorter(changes(times, rows, TOLERANCES.get(path[-1], TOLERANCE)))

    return merged(made[0], ())


def shorter(numbers, digits=5):
    if numbers and isinstance(numbers[0], list):
        return [rounded([moment[0]], 3) + rounded(moment[1:], digits) for moment in numbers]
    return rounded(numbers, digits)


def digits(numbers):
    """Five digits are enough for a matrix, wherever its point is."""
    rows = numbers if isinstance(numbers[0], list) else [numbers]
    out = [[float(f"{n:.5g}") if abs(n) > 1e-6 else 0 for n in row] for row in rows]
    out = [[int(n) if n == int(n) else n for n in row] for row in out]
    return out if isinstance(numbers[0], list) else out[0]


def is_always(numbers, value):
    rows = [row[1:] for row in numbers] if numbers and isinstance(numbers[0], list) else [numbers]
    return all(x == value for row in rows for x in row)


def tidy(made):
    """Leaves out what does nothing."""
    out = {}
    for name, step in made.items():
        if isinstance(step, dict) and name != "look":
            step = tidy(step)
            matters = {"glow": ["color"], "push": ["by"], "effect": ["how", "push"]}.get(name)
            if matters and all(is_always(step[number], 0) for number in matters):
                continue
        elif step is None or step is False or (name == "kind" and not step):
            continue
        elif name in ("roll", "turn", "light") and is_always(step, 0) or name == "corners" and is_always(step, 1):
            continue
        out[name] = step
    return out


def windows(shows, length):
    """[[from, to], ...] for when something can be seen, or None if that is always."""
    count = max(round(length * 30), 1)
    on = [shows(i * length / count) for i in range(count)]
    if all(on):
        return None
    edges = [i for i in range(count + 1) if (i < count and on[i]) != (i > 0 and on[i - 1])]
    return [rounded([a * length / count, b * length / count], 3) for a, b in zip(edges[::2], edges[1::2])]


def corners_with(bounds, at):
    """Where a matrix puts the middle of something, and how far it goes in each direction then."""
    middle, extent = bounds
    rows = [at[row * 4 : row * 4 + 4] for row in range(3)]
    out = [sum(n * m for n, m in zip(row, middle)) + row[3] for row in rows]
    return out + [n * wide for row in rows for n, wide in zip(row, extent)]


class Models:
    """Makes the list."""

    def __init__(self, parts, unity):
        self.parts, self.lists, self.materials = parts, Lists(parts, unity), Materials(parts)
        self._bounds = {}
        self.unknown = set()  # paint programs that aren't in model_paints.py
        self.ambient = None  # the color of the light, if the scene isn't in a light of its own

    def model(self, thing, about):
        scene = Scene(self.parts, thing)
        timeline = scene.timeline
        recordings, numbers = [], {}
        for i, node in enumerate(scene.nodes):
            if node.recording and node.mesh and any(scene.shows(i, time) for time in moments(timeline.length or 1)):
                texture = self.parts.follow(scene.file, node.recording["AnimationTexture"])
                numbers[i] = len(recordings)
                recordings.append(self._recording(read_recording(node.recording), self.lists.texture(texture)))
        whole = max((r["span"] / r["rate"] for r in recordings), default=0)
        length = timeline.length or whole or 10
        things = []
        for i, node in enumerate(scene.nodes):
            if not (node.mesh and node.drawn):
                continue
            when = windows(lambda time, i=i: scene.shows(i, time), length)
            if when == []:
                continue
            every = scene.every(i)
            times = moments(every or length)
            places = [scene.at(i, time) for time in times]
            at = changes(times, places, ONE_PIXEL, [self._corners(node.mesh, place) for place in places])
            for piece, key in enumerate(node.materials):
                made = key and self._thing(scene, i, piece, self.materials[key], moments(length))
                if made:
                    thing = {"mesh": made.pop("mesh"), "piece": piece, "at": digits(at)} | made
                    if i in numbers:
                        thing["recording"] = numbers[i]
                    if when:
                        thing["when"] = when
                    if every and isinstance(at[0], list):
                        thing["every"] = rounded([every], 3)[0]
                    things.append((self.materials[key]["queue"], node.order, i, piece, thing))
        things.sort(key=lambda t: t[:4])
        model = {"length": rounded([length], 3)[0], "view": VIEW, "recordings": recordings}
        if timeline.idle and timeline.idle[1] - timeline.idle[0] < length - 0.05:
            model["idle"] = rounded(timeline.idle, 3)
        clear = rounded([about["clear"][part] for part in "rgb"], 3)
        if any(clear):
            model["clear"] = clear
        behind = number(about["backdrop"]) and self.parts.numbered(number(about["backdrop"]), "Texture2D")
        if behind:
            model["backdrop"] = self.lists.texture(behind)
        for name, fields in (("plane", POINTS), ("wall", BEHIND)):
            own = self.parts.numbered(number(about[name]), "GameObject") if number(about[name]) else None
            mesh = own and next((n.mesh for n in Scene(self.parts, own).nodes if n.mesh), None)
            if mesh and (name != "plane" or self._fits(mesh)):
                model[name] = self._for_frame(mesh, fields)
        return model | {"things": [thing for *_, thing in things]}

    def _recording(self, made, texture):
        _, width, height, *_ = self.lists.textures[texture]
        if 2 * math.ceil(made["points"] * made["frames"] / width) + 1 > height:
            raise ValueError("there is a recording that is larger than its texture")
        return made | {"rate": rounded([made["rate"]])[0], "span": rounded([made["span"]])[0], "texture": texture}

    def _for_frame(self, mesh, fields):
        """The number of a mesh that takes the place of one in the card's frame. The app needs it to be stored like
        those."""
        number = self.lists.model(mesh, fields)
        row = self.lists.meshes[number]
        if row["at"][:2] != [0, 4] or row["at"][2] != row["uv"][2]:
            raise ValueError("a mesh for the card's frame is stored in an unknown way")
        return number

    def _fits(self, mesh):
        """Whether a scene looks right on the card's own mesh. If it doesn't, the usual one is better.

        Isiset's shows the picture wider than it is, and her scene doesn't fit the opening then. On Blizzard's own
        picture of the card it is like on the usual mesh. Y'Shaarj's has no gap under the name of the card, so a strip
        of his scene would be seen there, and would hide half of the gem."""
        tree = self.parts.tree(mesh)
        points = self._points(mesh, tree)
        right, up = (column(tree, points, 0, place) for place in (0, 2))
        places = [column(tree, points, UV, which) for which in (0, 1)]
        across, high = ((max(uv) - min(uv)) / (max(at) - min(at)) for uv, at in zip(places, (right, up)))
        if abs(across / high - 1) > MOST_STRETCH:
            return False
        return not covers(list(zip(*places)), corners_of(tree), UNDER_THE_NAME)

    def _corners(self, mesh, at):
        """The middle of a mesh, and how far it goes in each direction, with this matrix."""
        if mesh not in self._bounds:
            around = self.parts.tree(mesh)["m_LocalAABB"]
            self._bounds[mesh] = [[*around[field].values()] for field in ("m_Center", "m_Extent")]
        return corners_with(self._bounds[mesh], at)

    def _thing(self, scene, i, piece, material, times):
        numbers = [scene.material(i, piece, material, time) for time in times]
        if all(now == numbers[0] for now in numbers):
            times, numbers = times[:1], numbers[:1]
        is_clear = [setting(material, state) for state in material["blend"]] != OPAQUE
        made = [paint(material, now, is_clear, self.ambient) for now in numbers]
        if made[0] is None:
            return None
        if not is_known(material["shader"]):
            self.unknown.add(material["shader"])
        made = self._listed(tidy(moving(made, times)))
        if "color" in made and is_always(made["color"], 0):
            return None
        fields = POINTS | (BONES if scene.nodes[i].bones else {})
        if '"second":' in json.dumps(made):
            fields["uv2"] = UV2
        if "rim" in made:
            fields["normal"] = NORMAL
        mesh = scene.nodes[i].mesh
        if made.pop("points", False) and self._has_colors(mesh):
            made["points"] = True
            fields["tint"] = COLORS
        if scene.nodes[i].recording:
            fields["number"] = self._numbers(mesh)
        out = {"mesh": self._mesh(mesh, fields), "paint": made}
        if not made.get("cuts"):
            blend = [setting(material, state) for state in material["blend"]]
            if blend != OPAQUE:
                out["blend"] = blend
            else:
                made["solid"] = True
                made.pop("even", None)
            if blend[0] == SRC_ALPHA and "mask" in made and "effect" not in made:
                made["mask"]["fades"] = True  # Taking the color away too would leave something dark behind.
        cull = setting(material, material["cull"])
        if cull != FRONT_ONLY:
            out["cull"] = cull
        if not setting(material, material["writes"]) and not made.get("cuts"):
            out["flat"] = True
        return out

    def _mesh(self, mesh, fields):
        """The number of a mesh in our list."""
        return self.lists.model(mesh, fields)

    def _has_colors(self, mesh):
        return COLORS in Lists.layout(self.parts.tree(mesh))

    def _listed(self, made):
        """The same with the numbers of the textures in our list."""
        out = {}
        for name, step in made.items():
            if name in ("texture", "flow", "mask", "main") and isinstance(step, (tuple, list)):
                out[name] = self.lists.texture(tuple(step))
            elif isinstance(step, dict):
                out[name] = self._listed(step)
            elif isinstance(step, list) and step and all(isinstance(one, dict) for one in step):
                out[name] = [self._listed(one) for one in step]
            else:
                out[name] = step
        return out

    def _numbers(self, mesh):
        """Which of Unity's places on textures says what point of the recording it is."""
        tree = self.parts.tree(mesh)
        return point_numbers(tree, self._points(mesh, tree))

    def _points(self, mesh, tree):
        apart = tree["m_StreamData"]
        return self.parts.apart(mesh, apart) if apart["path"] else bytes(tree["m_VertexData"]["m_DataSize"])


def column(tree, points, channel, which):
    """One of the numbers that all points of a mesh have there."""
    return [row[which] for row in columns(tree, points, channel)]


def covers(places, corners, spot):
    """Whether any triangle has this spot in it. Each three of `corners` say which of the places make a triangle."""
    for a, b, c in zip(*[iter(places[corner] for corner in corners)] * 3):
        sides = [
            (q[0] - p[0]) * (spot[1] - p[1]) - (q[1] - p[1]) * (spot[0] - p[0]) for p, q in ((a, b), (b, c), (c, a))
        ]
        if min(sides) > 0 or max(sides) < 0:
            return True
    return False


def point_numbers(tree, points):
    """Which of Unity's places on textures has the numbers of a recording's points. The second number is always the same
    there. If a mesh needs more places on textures, those numbers come after them."""
    layout = Lists.layout(tree)
    best, most = UV2, -1
    for channel in range(UV2, UV2 + 3):
        if channel not in layout or layout[channel].kind > 1:
            continue
        middle = sum(abs(n - MIDDLE) < 0.001 for n in column(tree, points, channel, 1))
        if middle > most:
            best, most = channel, middle
    return best


def read_models(game):
    reader = Reader(game)
    parts = Parts(game, reader)
    collectible = read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: card for card, n in parts.cards.items() if card in collectible}
    found = {}
    for _, definitions in reader.many("Card definitions", set(cards), parts.where, models_in):
        found |= {cards[n]: about for n, about in definitions.items()}
    makes = Models(parts, reader.unity)
    models, numbers, listed, odd = [], {}, {}, collections.Counter()
    for card, about in sorted(found.items()):
        key = json.dumps(about, sort_keys=True)
        thing = parts.numbered(about["model"], "GameObject")
        if key not in numbers:
            numbers[key] = None
            if thing is None or parts.tree(thing)["m_Name"].startswith(SCENE) or SCENE in parts.tree(thing)["m_Name"]:
                odd["with a scene, or without a model"] += 1
                continue
            try:
                model = makes.model(thing, about)
            except (ValueError, KeyError, IndexError) as e:
                # One model that is made in a new way shouldn't keep all others from being listed.
                traceback.print_exc()
                odd[f"that can't be read: {e!r}"] += 1
                continue
            numbers[key] = len(models)
            models.append(model)
        if numbers[key] is not None:
            listed[card] = numbers[key]
    for why, count in odd.items():
        print(f"Left out {count} {why}", file=sys.stderr)
    if makes.unknown:
        print("Only drawn plainly, because these are unknown: " + ", ".join(sorted(makes.unknown)), file=sys.stderr)
    lists = makes.lists
    return {
        "cards": listed,
        "models": models,
        "meshes": lists.meshes,
        "textures": lists.textures,
        "pieces": lists.pieces,
        "files": lists.files,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=pathlib.Path, required=True)
    args = parser.parse_args()
    game = Game()
    found = read_models(game)
    if len(found["cards"]) < 100:
        sys.exit(f"Not written: only {len(found['cards'])} diamond cards")
    head = {"version": game.version, "servers": game.servers}
    part = args.out.with_suffix(".part")
    part.write_text(json.dumps(head | found, separators=(",", ":")))
    part.replace(args.out)  # so a half-written list never counts as one
    print(
        f"{len(found['cards'])} diamond cards with {len(found['models'])} models, {len(found['meshes'])} meshes and "
        f"{len(found['textures'])} textures"
    )


if __name__ == "__main__":
    main()
