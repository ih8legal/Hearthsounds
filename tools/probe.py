"""Scratch: which scenes are run by a state machine, and what that refers to."""
import collections, json
from game_files import Game, check, unpack
from game_parts import Parts
from game_sounds import Reader
from diamond_models import Models, Scene
from card_links import number
import card_links
from unity_file import UnityFile
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = tree["m_DiamondModel"]
    return out

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    collectible = card_links.read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: c for c, n in parts.cards.items() if c in collectible and not c.startswith("HERO")}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    done = {}; kinds = collections.Counter()
    for card, path in sorted(found.items()):
        if path in done: continue
        done[path] = card
        thing = parts.numbered(number(path), "GameObject")
        if not thing: print("NONE", card); continue
        scene = Scene(parts, thing); file = parts.file(thing[0]); line = []
        for i, node in enumerate(scene.nodes):
            place = next(p for p, k in scene._by_place.items() if k == i and file.kind(p) == "GameObject")
            for c in file.tree(place)["m_Component"]:
                c = c["component"]["m_PathID"]; kind = file.kind(c)
                if kind == "PlayableDirector":
                    t = file.tree(c); a = parts.follow(thing[0], t["m_PlayableAsset"]); line.append(f"DIRECTOR on={t['m_Enabled']} asset={parts.tree(a)['m_Name'] if a else None} play={t.get('m_InitialState')} wrap={t.get('m_WrapMode')}")
                elif kind == "Animator":
                    t = file.tree(c); a = parts.follow(thing[0], t["m_Controller"]); line.append(f"ANIMATOR {node.name[:18]} on={t['m_Enabled']} {parts.tree(a)['m_Name'] if a else None}")
                elif kind == "Animation": line.append(f"ANIMATION {node.name[:18]}")
                elif kind == "MonoBehaviour":
                    t = file.tree(c)
                    if "AnimationTexture" in t: line.append(f"VAT on={t['m_Enabled']} {[(x['name'], x['frameRange']['x'], x['frameRange']['y']) for x in t['AnimationData']]} speed={t['AnimationSpeed']:.2f}")
                    elif "fsm" in t:
                        states = t["fsm"]["states"]; refs = []
                        for s in states:
                            data = s.get("actionData") or {}
                            for f, v in data.items():
                                if isinstance(v, list):
                                    for x in v:
                                        if isinstance(x, dict) and "m_PathID" in x and x["m_PathID"]:
                                            a = parts.follow(thing[0], x); refs.append((s["name"], parts.kind(a) if a else None, (parts.tree(a).get("m_Name") if a else None)))
                        line.append(f"FSM on={t['m_Enabled']} {[(s['name'], [n.split('.')[-1] for n in (s.get('actionData') or {}).get('actionNames', [])]) for s in states]} REFS {refs[:12]}")
        print("SCENE", card, "timeline", round(scene.timeline.length, 2), "|", " | ".join(line)[:1900])
