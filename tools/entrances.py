#!/usr/bin/env python3
"""List how the current Hearthstone version lets its best minions come into play.

    pip install UnityPy==1.25.4
    python3 tools/entrances.py --out entrances

About a thousand minions have an entrance of their own. A card's definition names it as "m_CustomSummonSpellPath". It is
a prefab, and entrance_show.py finds out what happens in it.

The result is a folder with a file for each entrance, whose name is the start of its SHA-1, and "entrances.json" with

- cards: {card: name of its file}
- sounds: {name of the file: [[clip, seconds, volume, maybe how long]]}
- voice: {name of the file: after how many seconds the minion's own sounds begin}, if that isn't right away

A file has what the app needs to play an entrance. Like the lists for whole cards and diamond cards it only has numbers
and places on Blizzard's server, and no picture or model.

- servers, files, pieces, textures, meshes: like in diamond_models.py. Some things have one of Unity's own meshes: -1 is a
  square that stands, and -2 one that lies on the board and is ten times as large.
- length: after how many seconds nothing is left of it.
- lands: after how many seconds the minion is in its place.
- card: where the minion is: "at" is like for things, and "when" like there.
- shake: how far the camera is moved about, as moments with [second, how far].
- shade: the color that everything around the minion is multiplied with, as moments with [second, red, green, blue].
- things: like in diamond_models.py, in the order in which they are painted. Things with "system" are particles, see
  particles.py. They have no mesh, or the one that each of the particles is. "plays" has [from, until it makes no new
  ones, until all are gone], and the last two are null if that never happens. "subs" has other systems that start at a
  particle. Those have no "plays". A thing that "follows" another one is the ribbons that this one's particles leave
  behind. "bones" has the places of the bones that hold a mesh, or null for the ones that hold nothing.

All places are around the middle of the minion's place on the board: to the right, up from the board, and away from us.
"""

import argparse
import collections
import hashlib
import json
import math
import multiprocessing
import os
import pathlib
import sys
import traceback

import particles
from card_frames import NOWHERE, rounded
from card_frames import times as put_in
from card_links import number, read_tables
from diamond_models import Models, changes, corners_with, digits, moments, windows
from entrance_show import ACTOR, AMBIENT, LONGEST, Show
from game_files import Game, check, unpack
from game_parts import Lists, Parts
from mesh_points import NORMAL, PLACE, columns, corners_of, held, scattered
from model_paints import is_known
from unity_file import Reader, UnityFile

SUMMON = "m_CustomSummonSpellPath"
AFTER = 3  # how many seconds of it still matter when the minion is in its place
FINE = 0.008  # the app shows about 140 pixels for each unit
SEE_THROUGH = 2500  # The game paints everything with a higher number after the solid things, the farthest first.
FLAT_SQUARE, BIG_SQUARE = -1, -2
BOUNDS = {FLAT_SQUARE: ([0, 0, 0], [0.5, 0.5, 0]), BIG_SQUARE: ([0, 0, 0], [5, 0, 5])}
# Their corners, and which way these face
SQUARES = {
    FLAT_SQUARE: ([[x, y, 0] for y in (-0.5, 0.5) for x in (-0.5, 0.5)], [[0, 0, -1]] * 4),
    BIG_SQUARE: ([[x, 0, z] for z in (-5, 5) for x in (-5, 5)], [[0, 1, 0]] * 4),
}
STARTS = 48  # so many places are enough for particles that begin anywhere on a mesh
MOST_BONES = 75  # as many as every phone has room for
MOST_PROCESSES = 5  # Each takes about 3 GB of memory.
ONLY_TRAILS = 5  # Unity's number for particles that aren't painted themselves
AROUND = [0, 0, 0], [1, 1, 1]  # of particles
LOCAL_SCALE = 1
# Unity's numbers for ways of blending: how much of the new color, and how much of the one that is there.
ZERO, ONE, OLD_COLOR, NEW_COLOR, ONE_MINUS_NEW_COLOR, ONE_MINUS_ALPHA = 0, 1, 2, 3, 6, 10
DARKENING = [[OLD_COLOR, ZERO], [ZERO, NEW_COLOR], [OLD_COLOR, NEW_COLOR]]


def summons_in(job):
    """{number of a card: number of its entrance} from the cards' definitions."""
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if number(tree.get(SUMMON)):
                out[n] = number(tree[SUMMON])
    return out


def with_scale(at, size):
    """The same place and turn with another size."""
    lengths = [math.hypot(*at[column:11:4]) or 1 for column in range(3)]
    return [n if i % 4 == 3 else n / lengths[i % 4] * size[i % 4] for i, n in enumerate(at)]


class LeftOut(Exception):
    """Why the app can't show an entrance. Its cards come down like all others."""


class Entrances(Models):
    """Makes the files."""

    def __init__(self, parts, unity):
        super().__init__(parts, unity)
        self._unity, self.odd = unity, collections.Counter()
        self.ambient = [AMBIENT[c] for c in "rgb"]

    def entrance(self, thing):
        """(what is in the file, what can be heard, when the minion's own sounds begin)"""
        show = Show(self.parts, thing)
        self.lists = Lists(self.parts, self._unity)
        self.odd.update({f"{what}" for what in show.odd} | {f"action {what}" for what in show.stage.unknown})
        length = min(LONGEST, show.lands + AFTER)
        if any(show.shows(i, time) for i in show.films for time in moments(length)):
            raise LeftOut("it shows pictures of its own parts")
        found, subs = [], self._subs(show)
        started = {j for some in subs.values() for j, _ in some}
        for i, node in enumerate(show.nodes):
            if not node.materials or not (node.mesh or node.system) or not (node.drawn or i in show.visible):
                continue
            for made in (
                self._particles(show, i, length, i in started) if node.system else self._meshes(show, i, length)
            ):
                found.append((*self._order(show, i, made), i, len(found), made))
        found.sort(key=lambda one: one[:-1])
        numbers = {i: at for at, (*_, i, _, made) in enumerate(found) if "system" in made}
        placed = {id(made): at for at, (*_, made) in enumerate(found)}
        for *_, i, _, made in found:
            own = [{"system": numbers[j]} | about for j, about in subs.get(i, ()) if j in numbers]
            if own and "system" in made:
                made["subs"] = own
            if "follows" in made:
                made["follows"] = placed[id(made["follows"])]
                if not made["plays"]:
                    del made["plays"]
        things = [made for *_, made in found]
        if not things:
            raise LeftOut("there is nothing to see")
        for made in things:
            made.pop("queue")
            made.pop("order")
        times = moments(length)
        seen = to_the_end(windows(lambda time: show.actor.shows(time), length), length)
        card = {
            "at": digits(changes(times, [show.matrix(ACTOR, t) for t in times], FINE, self._card_corners(show, times)))
        }
        out = {
            "length": rounded([self._ends(things, length)], 3)[0],
            "lands": rounded([show.lands], 3)[0],
            "card": card | ({"when": seen} if seen is not None else {}),
            "things": things,
        }
        shakes = [[self._shake(show, time)] for time in times]
        if any(much for (much,) in shakes):
            out["shake"] = [rounded(row, 3) for row in changes(times, shakes, 0.004)]
        shades = [show.shade(time) for time in times]
        if any(abs(n - 1) > 0.01 for row in shades for n in row):
            out["shade"] = [rounded(row, 3) for row in changes(times, shades, 0.01)]
        out |= {"meshes": self.lists.meshes, "textures": self.lists.textures}
        out |= {"pieces": self.lists.pieces}
        out |= {"files": [dict(zip(("key", "start"), file)) for file in self.lists.files]}
        return out, heard(show.stage), rounded([show.stage.voice], 3)[0]

    def _subs(self, show):
        """{thing: [(another thing, about that)]} for particles that start others."""
        out = {}
        for i, node in enumerate(show.nodes):
            for reference, about in particles.after(node.system) if node.system else ():
                other = show.by_place(reference["m_PathID"]) if not reference["m_FileID"] else None
                if other is not None and other != i:
                    out.setdefault(i, []).append((other, about))
        return out

    def _order(self, show, i, made):
        """What says when a thing is painted: solid ones first, and the others from the lowest to the highest."""
        node, solid = show.nodes[i], made["queue"] <= SEE_THROUGH
        begins = made["plays"][0] if made.get("plays") else (made.get("when") or [[0]])[0][0]
        height = show.at(i, begins + 0.1)[7] - node.fudge
        return not solid, node.order, made["queue"], 0 if solid else round(height, 2)

    def _meshes(self, show, i, length):
        when = to_the_end(show.seen(i, length), length)
        if when == []:
            return
        times = moments(length)
        if when is not None:  # Nobody sees where it is at other times.
            near = length / len(times) * 1.01
            times = [t for t in times if any(begins - near <= t <= ends + near for begins, ends in when)]
        mesh = show.nodes[i].mesh
        bones = self._bones(show, i, times) if show.nodes[i].bones else None
        if bones:  # They say where it is, whatever it is in.
            at = NOWHERE
        else:
            places = [show.at(i, time) for time in times] if show.moves(i) else [show.at(i, times[0])]
            at = changes(times[: len(places)], places, FINE, [self._corners(mesh, place) for place in places])
        for piece, key in enumerate(show.nodes[i].materials):
            made = key and self._made(show, i, piece, key, times)
            if made:
                made |= {"bones": bones} if bones else {}
                yield {"piece": piece, "at": digits(at)} | made | ({"when": when} if when else {})

    def _bones(self, show, i, times):
        """Where each bone takes what it holds. There is None for the ones that hold nothing."""
        node = show.nodes[i]
        tree = self.parts.tree(node.mesh)
        found = held(tree, self._points(node.mesh, tree))
        if not found:
            return None
        if max(found) >= MOST_BONES:
            raise ValueError(f"a mesh with {max(found) + 1} bones")
        out = []
        for n in range(max(found) + 1):
            bone = show.by_place(node.bones[n]["m_PathID"]) if n in found and n < len(node.bones) else None
            if bone is None:
                out.append(None if n not in found else NOWHERE)
                continue
            back = [tree["m_BindPose"][n][f"e{row}{column}"] for row in range(3) for column in range(4)]
            own = times if show.moves(bone) else times[:1]
            places = [put_in(show.at(bone, time), back) for time in own]
            out.append(digits(changes(own, places, FINE, [corners_with(found[n], place) for place in places])))
        return out

    def _particles(self, show, i, length, is_started):
        """@param is_started: it only makes particles where another one's are"""
        node = show.nodes[i]
        trail = particles.trail(node.system) if len(node.materials) > 1 and node.materials[1] else None
        shown = node.materials[0] and node.face["m_RenderMode"] != ONLY_TRAILS
        if not shown and not trail:
            return
        for begins, stops, gone in [[None] * 3] if is_started else show.runs(i):
            if begins is not None and begins >= length:
                continue
            times = [t for t in moments(length) if begins is None or begins - 0.05 <= t <= gone + 0.05]
            behind = times and trail and self._made(show, i, 1, node.materials[1], times)
            made = times and shown and self._made(show, i, 0, node.materials[0], times)
            if not made and not behind:
                continue
            system = particles.system(node.system)
            places = [show.at(i, time) for time in times] if show.moves(i) else [show.at(i, times[0])]
            if system.pop("scaling", 0) == LOCAL_SCALE:
                places = [with_scale(place, node.at[2]) for place in places]
            elif node.system["scalingMode"]:
                system["scaling"] = node.system["scalingMode"]
            if system.get("shape", {}).get("type") == particles.ON_A_MESH:
                system["shape"]["points"] = self._starts(show, i)
            if behind:
                system["trail"] = trail
            corners = [self._corners(None, place) for place in places]
            out = {
                "system": system,
                "face": particles.face(node.face),
                "at": digits(changes(times[: len(places)], places, FINE, corners)),
            }
            out |= made or behind
            out["paint"]["points"] = True
            seen = None if begins is None else to_the_end(show.seen(i, length), length)
            if begins is not None:
                out["plays"] = [None if t == math.inf else rounded([t], 3)[0] for t in (begins, stops, gone)]
            if seen is not None:
                seen = [span for span in seen if span[0] < gone and span[1] > begins]
                if not seen:
                    continue
                if len(seen) > 1 or seen[0][0] > begins + 0.001 or seen[0][1] < min(gone, length) - 0.001:
                    out["when"] = seen
            if behind:
                behind["paint"]["points"] = True
                when = {"when": out["when"]} if "when" in out else {}
                yield {"follows": out, "at": NOWHERE, "plays": out.get("plays")} | behind | when
            if not made:
                out["when"] = []  # Only what is behind them can be seen.
            yield out

    def _starts(self, show, i):
        """Where the particles of a system can begin that come from a mesh, and which way they fly then."""
        mesh = show.mesh(show.nodes[i].system["ShapeModule"]["m_Mesh"])
        if mesh is None:
            return []
        if isinstance(mesh, int):
            points = scattered(*SQUARES[mesh], [0, 1, 2, 2, 1, 3], STARTS)
        else:
            tree = self.parts.tree(mesh)
            raw = self._points(mesh, tree)
            points = scattered(columns(tree, raw, PLACE), columns(tree, raw, NORMAL), corners_of(tree), STARTS)
        return [rounded(point, 3) for point in points]

    def _made(self, show, i, piece, key, times):
        """The paint of a thing and its mesh, or None if it can't be seen."""
        try:
            material = self.materials[key]
            made = self._thing(show, i, piece, material, times if show.changes(i) else times[:1])
        except (ValueError, KeyError) as e:
            self.odd[f"left out: {e!r}"[:70]] += 1
            return None
        if not made:
            return None
        if not is_known(material["shader"]):
            self.odd[f"paint {material['shader']}"] += 1
        if made["mesh"] is None:
            del made["mesh"]
        on_board(made)
        return made | {"queue": material["queue"], "order": show.nodes[i].order}

    def _mesh(self, mesh, fields):
        return mesh if mesh is None or isinstance(mesh, int) else super()._mesh(mesh, fields)

    def _has_colors(self, mesh):
        return not (mesh is None or isinstance(mesh, int)) and super()._has_colors(mesh)

    def _corners(self, mesh, at):
        if mesh is None or isinstance(mesh, int):
            self._bounds[mesh] = BOUNDS.get(mesh, AROUND)
        return super()._corners(mesh, at)

    def _card_corners(self, show, times):
        return [self._corners(None, show.matrix(ACTOR, time)) for time in times]

    @staticmethod
    def _shake(show, time):
        found = [
            much * strength((time - at) / lasts) for at, lasts, much, strength in show.shakes if at <= time < at + lasts
        ]
        return max(found, default=0)

    @staticmethod
    def _ends(things, length):
        """After how many seconds nothing can be seen any longer."""
        ends = 0
        for made in things:
            if "system" in made:
                begins, stops, gone = made.get("plays", [0, None, None])
                ends = max(
                    ends, min(length if gone is None else gone, begins + particles.longest(made["system"], stops))
                )
            else:
                ends = max(ends, max(to for _, to in made["when"]) if "when" in made else length)
        return min(ends, length)


def to_the_end(spans, length):
    """The same spans, but what can still be seen at the end doesn't go away then. The app may look a moment later."""
    return spans and [[begins, ends if ends < length - 0.001 else ends + 1] for begins, ends in spans]


def on_board(made):
    """Changes how a thing is blended. The app paints an entrance on something see-through over the board. So alpha has to
    say how much of the board is hidden, which the game doesn't need."""
    if "blend" not in made:
        return
    source, target = made["blend"][:2]
    if [source, target] in DARKENING:
        made["paint"]["shades"] = True
    if target == ONE_MINUS_NEW_COLOR:
        made["paint"]["shines"] = True
    made["blend"] = [source, target, *([ZERO, ONE] if target == ONE else [ONE, ONE_MINUS_ALPHA])]


def heard(stage):
    """[[clip, second, volume, maybe how long]] for what can be heard. Of several clips the game picks one at random, and
    this the first one."""
    out = {}
    for one in sorted(stage.heard, key=lambda one: one.at):
        known = out.setdefault((one.clips[0], one.at), one)
        known.volume, known.ends = max(known.volume, one.volume), max(known.ends, one.ends)
    rows = [[clip, at, one.volume, round(one.ends - at, 3)] for (clip, at), one in out.items()]
    return [row if row[3] < math.inf else row[:3] for row in rows if row[3] > 0]


class Work:
    """Makes the files in several processes. Each of them has a copy of everything that was read before."""

    def __init__(self, makes, servers, folder):
        self._makes, self._servers, self._folder = makes, servers, folder

    def __call__(self, number):
        """(number of the entrance, name of its file or None, what can be heard, when the minion's own sounds begin, what
        was odd, and which paints aren't known)"""
        makes = self._makes
        makes.odd.clear()
        makes.unknown.clear()
        name, sounds, voice = None, [], 0
        try:
            thing = makes.parts.numbered(number, "GameObject")
            if thing:
                made, sounds, voice = makes.entrance(thing)
                text = json.dumps({"servers": self._servers} | made, separators=(",", ":"))
                name = hashlib.sha1(text.encode()).hexdigest()[:10]
                (self._folder / f"{name}.json").write_text(text)
            else:
                makes.odd["left out: not in the game any more"] += 1
        except LeftOut as e:
            makes.odd[f"left out: {e}"] += 1
        except (ValueError, KeyError, IndexError, TypeError) as e:
            # One entrance that is made in a new way shouldn't keep all others from being listed.
            traceback.print_exc()
            makes.odd[f"left out: {e!r}"[:70]] += 1
        makes.parts.forget(most=25)
        return number, name, sounds, voice, dict(makes.odd), set(makes.unknown)


def _begin(work):
    """Each process keeps this for all it does. It is too much to be sent to it again and again."""
    global _work
    _work = work


def _do(entrance):
    return _work(entrance)


def read_entrances(game, folder, only=()):
    """Writes a file for each entrance, and gives what goes into entrances.json. `only` can have the ids of some cards."""
    reader = Reader(game)
    parts = Parts(game, reader)
    collectible = read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: card for card, n in parts.cards.items() if card in (only or collectible)}
    wanted = collections.defaultdict(list)
    for _, found in reader.many("Card definitions", set(cards), parts.where, summons_in):
        for n, entrance in found.items():
            wanted[entrance].append(cards[n])
    out, odd, unknown = {"cards": {}, "sounds": {}, "voice": {}}, collections.Counter(), set()
    work = Work(Entrances(parts, reader.unity), game.servers, folder)
    # The ones that need the same files come one after the other.
    order = sorted(wanted, key=lambda n: parts.where.get(n) or "")
    with multiprocessing.get_context("fork").Pool(min(os.cpu_count(), MOST_PROCESSES), _begin, (work,)) as pool:
        for which, name, sounds, voice, own, paints in pool.imap_unordered(_do, order, chunksize=8):
            if name:
                out["cards"] |= dict.fromkeys(wanted[which], name)
                out["sounds"] |= {name: sounds} if sounds else {}
                out["voice"] |= {name: voice} if voice else {}
            odd.update(own)
            unknown |= paints
    for what, count in odd.most_common():
        print(f"{count} times: {what}", file=sys.stderr)
    if unknown:
        print("Only painted plainly, because these are unknown: " + ", ".join(sorted(unknown)), file=sys.stderr)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=pathlib.Path, required=True, help="a folder")
    parser.add_argument("--only", nargs="+", metavar="CARD", default=(), help="just these, for trying things out")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    game = Game()
    found = read_entrances(game, args.out, args.only)
    if len(found["cards"]) < 500 and not args.only:
        sys.exit(f"Not written: only {len(found['cards'])} cards have an entrance")
    found = {"version": game.version} | {name: dict(sorted(rows.items())) for name, rows in found.items()}
    (args.out / "entrances.json").write_text(json.dumps(found, separators=(",", ":")))
    print(f"{len(found['cards'])} cards with {len(set(found['cards'].values()))} entrances")


if __name__ == "__main__":
    main()
