"""Scratch: what the machines of some entrances do, and the scripts in them."""
import json, sys
from card_links import read_tables
from entrance_show import Show, Reading
from entrances import summons_in
from game_files import Game
from game_parts import Parts
from unity_file import Reader
def short(v):
    if isinstance(v, dict): return {k: short(x) for k, x in v.items() if k not in ("m_GameObject", "m_Script", "m_Enabled", "m_Name")}
    if isinstance(v, (list, tuple)): return [short(x) for x in v][:6]
    return round(v, 2) if isinstance(v, float) else v
def main(cards):
    game = Game(); reader = Reader(game); P = Parts(game, reader); by = {n: c for c, n in P.cards.items() if c in cards}
    for _, found in reader.many("Card definitions", set(by), P.where, summons_in):
        for n, x in found.items():
            thing = P.numbered(x, "GameObject"); f = P.file(thing[0]); effect = Reading(f).effect(thing[1]); m = effect["machine"] or {"states": {}}
            print("CARD", by[n], P.tree(thing)["m_Name"], "START", m.get("start"), "WAYS", m.get("ways"))
            for name, st in m["states"].items(): print("  STATE", name, "->", st["ways"], "|", "; ".join(f"{a} {json.dumps(short(g), default=str)[:230]}" for a, g in st["does"]))
            s = Show(P, thing)
            for i, node in enumerate(s.nodes):
                place = next((p for p, j in s._by_place.items() if j == i and f.kind(p) == "GameObject"), None)
                for c in f.tree(place)["m_Component"] if place else ():
                    c = c["component"]["m_PathID"]
                    if f.kind(c) in ("MonoBehaviour", "Animation", "Animator"):
                        t = f.tree(c); script = P.follow(thing[0], t["m_Script"]) if "m_Script" in t else None; cls = P.tree(script)["m_ClassName"] if script else f.kind(c)
                        if "fsm" in t and i == 0: continue
                        print("  NODE", node.path or "(root)", cls, "on" if t.get("m_Enabled") else "off", json.dumps(short({k: v for k, v in t.items() if k != "fsm"}), default=str)[:420])
