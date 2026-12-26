"""Scratch: what the machines of the oldest scenes change now, and what their animators do."""
import json
from game_files import Game, check, unpack
from game_parts import Parts
from game_sounds import Reader
import diamond_models
from diamond_models import Models, Scene, VIEW
from model_motion import Animation, crc
from card_links import number
from unity_file import UnityFile
CARDS = ("REV_022", "TSC_087", "AV_100", "AV_143", "AV_223", "AV_284", "EX1_298", "FP1_030", "LOE_011", "REV_934", "SW_448", "SCH_351", "SW_081")
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = {"model": tree["m_DiamondModel"], "plane": "", "wall": "", "backdrop": ""}
    return out

def short(x):
    t = json.dumps(x)
    return t if len(t) < 900 else t[:900] + f"...({len(t)})"

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    cards = {n: c for c, n in parts.cards.items() if c in CARDS}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    every = {n: c for c, n in parts.cards.items() if c.split("_")[0] not in ("CORE",)}
    all_of_them = {}
    for _, more in reader.many("All definitions", set(every), parts.where, about): all_of_them |= {every[n]: v for n, v in more.items()}
    for card, what in sorted(all_of_them.items()):
        thing = parts.numbered(number(what["model"]), "GameObject")
        if thing is None or "PortraitScene" in parts.tree(thing)["m_Name"]: continue
        try: line = Scene(parts, thing).timeline
        except Exception as e: print("BROKEN", card, repr(e)); continue
        if line.idle and line.idle[0] > 0.05: print("LATE IDLE", card, [round(x, 3) for x in line.idle], "length", round(line.length, 3), "machine" if line.placed or not line.length else "timeline")
    for card in CARDS:
        if card not in found: print("NONE", card); continue
        thing = parts.numbered(number(found[card]["model"]), "GameObject")
        scene = Scene(parts, thing)
        print("CARD", card, "idle", scene.timeline.idle, "length", scene.timeline.length)
        for i, node in enumerate(scene.nodes):
            if node.mesh or node.controller or node.machine:
                print("  NODE", card, i, node.name, "above", node.above, "active", scene._is_on(node), "drawn", node.drawn, "mesh", bool(node.mesh), "materials", [parts.tree(m)["m_Name"] if m else None for m in node.materials], "recording", bool(node.recording))
        for i, node in enumerate(scene.nodes):
            if not node.controller: continue
            tree = parts.tree(node.controller)
            clips = [parts.follow(node.controller[0], c) for c in tree.get("m_AnimationClips") or []]
            tos = dict((a, b) for a, b in tree.get("m_TOS") or [])
            print("  ANIMATOR", card, i, node.name, tree["m_Name"], "starts alone", node.animates, "clips", [(parts.tree(c)["m_Name"], round(Animation(parts.tree(c)).ends, 3), Animation(parts.tree(c)).repeats) if c else None for c in clips])
            for m in (tree.get("m_Controller") or {}).get("m_StateMachineArray") or []:
                m = m["data"]
                for k, s in enumerate(m["m_StateConstantArray"]):
                    s = s["data"]
                    nodes = s["m_BlendTreeConstantArray"][0]["data"]["m_NodeArray"] if s["m_BlendTreeConstantArray"] else []
                    print("    STATE", card, i, tos.get(s["m_NameID"], s["m_NameID"]), "DEFAULT" if k == m["m_DefaultState"] else "", "clip", [n["data"]["m_ClipID"] for n in nodes], "speed", s.get("m_Speed"), "loop", s.get("m_Loop"), "writes", s.get("m_WriteDefaultValues"), "to", [(t["data"]["m_DestinationState"], t["data"].get("m_HasExitTime"), t["data"].get("m_ExitTime"), len(t["data"]["m_ConditionConstantArray"])) for t in s["m_TransitionConstantArray"]])
            under = {}
            for j, n in enumerate(scene.nodes):
                k = j
                while k is not None and k != i: k = scene.nodes[k].above
                if k == i: under[crc("" if j == i else n.path[len(node.path) + 1 if node.path else 0:])] = f"{j}:{n.name}"
            for c in clips:
                if not c: continue
                t = parts.tree(c); a = Animation(t); seen = {}
                for (path, kind, what), curves in a._curves.items():
                    ts = [a.begins + (a.ends - a.begins) * q / 40 for q in range(41)]
                    moves = max(max(curve(x) for x in ts) - min(curve(x) for x in ts) for curve in curves.values())
                    seen.setdefault(under.get(path, path), []).append((kind, what if kind == 4 else hex(what), "moves" if moves > 1e-4 else [round(curve(0), 3) for curve in curves.values()]))
                print("    CLIP", card, i, t["m_Name"], short(seen))
        now = Models(parts, reader.unity); new = now.model(thing, found[card])
        read = diamond_models.read_machine; diamond_models.read_machine = lambda *a: None
        before = Models(parts, reader.unity); old = before.model(thing, found[card]); diamond_models.read_machine = read
        print("  MODEL", card, "length", new["length"], "idle", new.get("idle"), "things", len(new["things"]), "before", len(old["things"]), "bytes", len(json.dumps(new)), "before", len(json.dumps(old)))
        for k, (a, b) in enumerate(zip(new["things"], old["things"])):
            if a == b: continue
            for name in sorted(set(a) | set(b)):
                if a.get(name) != b.get(name):
                    if name == "paint":
                        for q in sorted(set(a["paint"]) | set(b["paint"])):
                            if a["paint"].get(q) != b["paint"].get(q): print("    DIFF", card, k, "paint", q, "now", short(a["paint"].get(q)), "was", short(b["paint"].get(q))[:300])
                    else: print("    DIFF", card, k, name, "now", short(a.get(name)), "was", short(b.get(name))[:300])
        if card in ("SCH_351", "LOE_011"): print("  WHOLE", card, json.dumps(new["things"])[:6000])
        if card == "EX1_298":
            for node in scene.nodes:
                for m in node.materials:
                    if m:
                        q = now.materials[m]; print("  MATERIAL", card, node.name, parts.tree(m)["m_Name"], q["shader"], "colors", {k: [round(x, 3) for x in v] for k, v in q["colors"].items()}, "floats", {k: round(v, 3) for k, v in q["floats"].items()}, "keywords", sorted(q["keywords"]))
