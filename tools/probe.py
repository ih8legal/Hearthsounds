"""Scratch: what the state machines of the oldest scenes do to materials."""
import json, struct
from game_files import Game, check, unpack
from game_parts import Parts
from game_sounds import Reader
from diamond_models import Models, Scene
from card_links import number
import card_links
from unity_file import UnityFile
CARDS = ("REV_022", "TSC_087", "AV_100", "AV_143", "AV_223", "AV_284", "EX1_298", "FP1_030", "LOE_011", "REV_934", "SW_448", "SCH_351", "SW_081", "BAR_048", "BAR_078", "CFM_637", "TSC_908")
KINDS = "Integer Boolean Float String Color ObjectReference LayerMask Enum Vector2 Vector3 Vector4 Rect Array Character AnimationCurve FsmFloat FsmInt FsmBool FsmString FsmGameObject FsmOwnerDefault FunctionCall FsmAnimationCurve FsmEvent FsmObject FsmColor Unsupported GameObject FsmVector3 LayoutOption FsmRect FsmEventTarget FsmMaterial FsmTexture Quaternion FsmQuaternion FsmProperty FsmVector2 FsmTemplateControl FsmVar CustomClass FsmArray FsmEnum".split()
LISTS = {"FsmFloat": "fsmFloatParams", "FsmInt": "fsmIntParams", "FsmBool": "fsmBoolParams", "FsmString": "fsmStringParams", "FsmOwnerDefault": "fsmOwnerDefaultParams", "FsmAnimationCurve": "animationCurveParams", "FsmObject": "fsmObjectParams", "FsmMaterial": "fsmObjectParams", "FsmColor": "fsmColorParams", "FsmGameObject": "fsmGameObjectParams", "String": "stringParams"}
def about(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = tree["m_DiamondModel"]
    return out

if __name__ == "__main__":
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    cards = {n: c for c, n in parts.cards.items() if c in CARDS}
    found = {}
    for _, more in reader.many("Card definitions", set(cards), parts.where, about): found |= {cards[n]: v for n, v in more.items()}
    first = True
    for card in CARDS:
        if card not in found: print("NONE", card); continue
        thing = parts.numbered(number(found[card]), "GameObject"); scene = Scene(parts, thing); file = parts.file(thing[0])
        def name_of(ref):
            i = scene._by_place.get(ref["m_PathID"]) if ref and not ref["m_FileID"] else None
            return f"{i}:{scene.nodes[i].name}" if i is not None else ("?" if ref and ref["m_PathID"] else None)
        def value(kind, data, pos, size, fsm):
            if kind in LISTS:
                row = data.get(LISTS[kind], []); 
                if not 0 <= pos < len(row): return f"{kind}@{pos}"
                x = row[pos]
                if kind == "String": return x
                if kind == "FsmAnimationCurve": return [[round(k["time"], 3), round(k["value"], 3)] for k in x["curve"]["m_Curve"]]
                if kind == "FsmOwnerDefault":
                    g = x["gameObject"]; return "owner" if not x["ownerOption"] else (f"${g['name']}" if g["useVariable"] else name_of(g["value"]))
                if kind == "FsmGameObject": return f"${x['name']}" if x["useVariable"] else name_of(x["value"])
                if x.get("useVariable"): return f"${x['name']}"
                v = x.get("value"); 
                if isinstance(v, dict) and "m_PathID" in v: a = parts.follow(thing[0], v); return parts.tree(a).get("m_Name") if a else None
                return round(v, 4) if isinstance(v, float) else v
            raw = bytes(b & 255 for b in data.get("byteData", [])[pos:pos + size])
            if kind == "Boolean": return bool(raw and raw[0])
            if kind in ("Integer", "Enum") and size == 4: return struct.unpack("<i", raw)[0]
            if kind == "Float" and size == 4: return round(struct.unpack("<f", raw)[0], 4)
            return f"{kind}({size})"
        for i, node in enumerate(scene.nodes):
            place = next(p for p, k in scene._by_place.items() if k == i and file.kind(p) == "GameObject")
            for f in file.parts(place):
                if "fsm" not in f: continue
                fsm = f["fsm"]
                if first: print("KEYS", list(fsm), list(fsm["states"][0]["actionData"])); first = False
                print("MACHINE", card, "on", i, node.name, "start", fsm["startState"], "floats", {v["name"]: round(v["value"], 3) for v in fsm["variables"]["floatVariables"]}, "colors", [(v["name"], v["value"]) for v in fsm["variables"]["colorVariables"]], "objects", [(v["name"], name_of(v["value"])) for v in fsm["variables"]["gameObjectVariables"]])
                for s in fsm["states"]:
                    data = s["actionData"]; starts = data["actionStartIndex"] + [len(data["paramName"])]
                    print("  STATE", card, s["name"], "->", [((t.get("fsmEvent") or {}).get("name"), t["toState"]) for t in s["transitions"]])
                    for a, action in enumerate(data["actionNames"]):
                        short = action.split(".")[-1]; on = data["actionEnabled"][a] if a < len(data["actionEnabled"]) else 1
                        if short.startswith("Particle") or short.startswith("iTween"): continue
                        got = {}
                        for p in range(starts[a], starts[a + 1]):
                            kind = KINDS[data["paramDataType"][p]] if data["paramDataType"][p] < len(KINDS) else str(data["paramDataType"][p])
                            try: v = value(kind, data, data["paramDataPos"][p], data["paramByteDataSize"][p], fsm)
                            except Exception as e: v = f"!{kind} {e!r}"
                            if v not in (None, "", False) and not (isinstance(v, str) and v.startswith(("FsmEvent", "Fsm"))): got[data["paramName"][p]] = v
                        print("    ACTION", card, s["name"], short, "" if on else "OFF", json.dumps(got, default=str)[:700])
