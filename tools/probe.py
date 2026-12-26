import json, subprocess, sys, time
if __name__ == '__main__':
    t = time.time(); r = subprocess.run([sys.executable, "tools/game_sounds.py", "--out", "/tmp/game-sounds.json"], capture_output=True, text=True); print("RAN", r.returncode, round(time.time() - t), "s", r.stdout[-300:], r.stderr[-900:])
    d = json.load(open("/tmp/game-sounds.json")); names = {n: s[0] for n, s in d["sounds"].items()}; placed = {n for n, s in d["sounds"].items() if len(s) > 1}
    casts = d["casts"]; print("CASTS", len(casts), "with a sound that can be fetched", sum(1 for h in casts.values() if any(c in placed for c, *_ in h)), "unknown clips", sum(1 for h in casts.values() for c, *_ in h if c not in names))
    import collections
    print("LONG", sorted(collections.Counter(int(max(x[1] for x in h)) for h in casts.values()).items()), "SIZE", len(json.dumps(casts)))
    for who in "CS2_029 EX1_279 CS2_032 CORE_CS2_093 CORE_EX1_312 EX1_277 CS1_112 CS2_084 EX1_407 DS1_185 EX1_259".split():
        print("CAST", who, [(names.get(c, "?")[:40], a, v) for c, a, v in casts.get(who) or casts.get("CORE_" + who) or []])
