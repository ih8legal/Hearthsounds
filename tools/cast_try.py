"""Scratch: plays all casts and prints what is heard."""
import collections, pickle
from spell_effects import Cast
def brief(c, key, pad, deep=0):
    kind, e = c.things.get(key, (None, None))
    if kind != "effect": print(pad, "??", key, kind); return
    m = e["machine"] or {"ways": {}, "states": {}}
    print(pad, e["name"], "wait", e["wait"], "ways", m["ways"], "sounds", {k: ([x.split(":")[0] for x in v["clips"]], v.get("volume"), v.get("awake")) for k, v in e["sounds"].items()})
    for s, d in m["states"].items():
        acts = [a + (str({k: v for k, v in g.items() if k in ("time", "finishEvent", "m_GameObject", "m_Sound", "m_OneShotClip") and v not in (None, "")}) if ("Audio" in a or a == "Wait" or "Playthrough" in a or a == "PlayAnimation") else "") for a, g in d["does"]]
        print(pad, "   ", s, d["ways"], [a for a in acts if not a.startswith(("Set", "Particle"))])
    for what, p in e["parts"].items():
        print(pad, "  >", what, {k: v for k, v in p.items() if k != "effect"})
        if deep < 3: brief(c, c.find(key[0], p["effect"])[0], pad + "     ", deep + 1)
def main(parts):
    all_, use, of = pickle.load(open("/tmp/casts.pickle", "rb"))
    things = {}; key_of = {}
    for w, (name, kind, data) in all_.items():
        if isinstance(w, tuple): things[w] = (kind, data)
        else: things[(name, "root " + w)] = (kind, data); key_of[w] = (name, "root " + w)
    spells = {c: n for n, cards in use.items() for c in cards if of[c] == 5}
    for who in "CS2_032 EX1_277 DS1_185 CS2_062 EX1_161".split():
        n = spells.get(who) or spells.get("CORE_" + who); c = Cast(things, parts.beside); print("BRIEF", who); brief(c, key_of[n], "B")
    out, after = {}, collections.Counter()
    for n, key in key_of.items():
        c = Cast(things, parts.beside); c.play(key, 0); out[n] = c
        for (k, state) in c.guessed: after[state] += 1
    print("AFTER", after.most_common(20))
