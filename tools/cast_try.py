"""Scratch: plays all casts and prints what is heard."""
import collections, pickle
from spell_effects import Cast
def main(parts):
    all_, use, of = pickle.load(open("/tmp/casts.pickle", "rb"))
    things = {}; key_of = {}
    for w, (name, kind, data) in all_.items():
        if isinstance(w, tuple): things[w] = (kind, data)
        else: things[(name, "root " + w)] = (kind, data); key_of[w] = (name, "root " + w)
    spells = {c: n for n, cards in use.items() for c in cards if of[c] == 5}
    out, guess, silent = {}, collections.Counter(), collections.Counter()
    for n, key in key_of.items():
        c = Cast(things, parts.beside); c.play(key, 0); out[n] = sorted(c.heard, key=lambda h: h.at)
        for k, state in c.guessed: guess[(state, tuple(sorted({a for s in things[k][1]["machine"]["states"].values() for a, _ in s["does"] if "Playthrough" in a or a in ("PlayAnimation", "TimelinePlay")})))] += 1
        if not out[n]: silent[(tuple(sorted(things[key][1]["parts"])), bool(things[key][1]["machine"]))] += 1
    print("SPELLS", len(spells), "with sound", sum(1 for n in spells.values() if out.get(n)), "effects", len(out), "with", sum(1 for h in out.values() if h))
    print("SILENT", silent.most_common(30)); print("GUESS", guess.most_common(40))
    print("COUNT", sorted(collections.Counter(len(h) for h in out.values()).items()), "ENDS", sorted(collections.Counter(int(h[-1].at - h[0].at) for h in out.values() if h).items()))
    for who in "CS2_029 EX1_279 CS2_024 CS2_032 CORE_CS2_093 CORE_EX1_312 EX1_277 CS1_112 CS2_022 CS2_025 EX1_238 CS2_087 EX1_161 CS2_009 EX1_173 CS2_234 CS2_062 BT_429 EX1_259 CS2_105 EX1_246 CS2_108 EX1_407 DS1_185 EX1_538 CS2_084 CS1_130 EX1_624 CS2_072".split():
        n = spells.get(who) or spells.get("CORE_" + who)
        print("CAST", who, things[key_of[n]][1]["name"][:50] if n in key_of else n, [(x.at, (x.clips[0] or "").split(":")[0][:36] if isinstance(x.clips[0], str) else x.clips[0], len(x.clips), x.volume) for x in out.get(n) or []])
    none = [n for n in out if not out[n]]
    print("LONE", [things[key_of[n]][1]["name"] + " " + use[n][0] for n in none[:60]])
