"""Scratch: loads the effects of all spells and counts what is in them."""
import collections, json, pickle, time
from casts import used
from game_files import check, unpack
from spell_effects import read_things
from unity_file import UnityFile

def job(j):
    entry, stored, wanted, unity = j
    file = UnityFile(check(entry, unpack(stored)), unity); places = {}
    for w in wanted:
        if isinstance(w, tuple): places[w] = w[1]
        else:
            roots = [p for p in file.together.get(w, []) if file.kind(p) == "GameObject"]
            if roots: places[w] = roots[-1]
    found = read_things(file, set(places.values())); name = entry[0].rsplit("/", 1)[-1]
    return {w: (name, *found[p]) for w, p in places.items() if p in found}

def refs(x, out):
    if isinstance(x, tuple) and len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], int) and not isinstance(x[1], bool): out.add(x)
    elif isinstance(x, dict):
        for v in x.values(): refs(v, out)
    elif isinstance(x, (list, tuple)):
        for v in x: refs(v, out)
    return out

def main():
    t0 = time.time(); game, reader, parts, use, of = used(None)
    todo = {n for n, cards in use.items() if any(of[c] in (3, 5, 7, 39) for c in cards)}
    all_, level = {}, 0
    while todo:
        where = {t: t[0] if isinstance(t, tuple) else parts.where.get(t) for t in todo}
        class Numbers(set): pass
        got = {}
        order = sorted(todo, key=str)
        import game_sounds
        wanted = collections.defaultdict(list)
        for t in order:
            if where[t] in reader.names: wanted[where[t]].append(t)
        files = [reader.names[n] for n in wanted]; print("LEVEL", level, len(todo), "things", len(files), "files", round(sum(f[2] for f in files) / 1e6), "MB", round(time.time() - t0), "s", flush=True)
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(8) as net, concurrent.futures.ProcessPoolExecutor() as cpu:
            for i in range(0, len(files), 16):
                part = files[i:i + 16]; stored = net.map(game.download, part)
                for d in cpu.map(job, [(f, s, wanted[f[0].rsplit("/", 1)[-1]], reader.unity) for f, s in zip(part, stored)]): got |= d
        all_ |= got; new = set()
        for key, (name, kind, data) in got.items():
            if kind != "effect": continue
            for inner, place in refs(data, set()):
                other = name if not inner else parts.beside(name, inner)
                if other: new.add((other, place))
        # only what can sound: parts of a super spell, and clips
        need = set()
        for key, (name, kind, data) in got.items():
            if kind != "effect": continue
            mine = [p["effect"] for p in data["parts"].values()]
            for s in ((data["machine"] or {}).get("states") or {}).values():
                for a, given in s["does"]:
                    if "Audio" in a: mine += refs(given, set())
            for inner, place in mine:
                other = name if not inner else parts.beside(name, inner)
                if other: need.add((other, place))
        todo = {t for t in need if t not in all_}; level += 1
        if level > 5: break
    pickle.dump((all_, dict(use), of), open("/tmp/casts.pickle", "wb"))
    kinds = collections.Counter(k for _, k, _ in all_.values()); print("ALL", kinds, round(time.time() - t0), "s")
    names, params, waits, ways = collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter(), collections.Counter()
    for name, kind, data in all_.values():
        if kind != "effect" or not data["machine"]: continue
        ways[" ".join(sorted(data["machine"]["ways"]))] += 1
        for s in data["machine"]["states"].values():
            for a, given in s["does"]:
                names[a] += 1
                for k, v in given.items():
                    if k in ("finishEvent", "m_FinishedEvent", "everyFrame", "m_EveryFrame", "m_WaitForFinish", "time", "m_Time", "duration") or "Audio" in a: params[a][(k, json.dumps(v)[:40])] += 1
    print("NAMES", names.most_common(90)); print("WAYS", ways.most_common(60))
    for a in names:
        if "Audio" in a: print("PARAMS", a, params[a].most_common(60))
    for a, n in names.most_common(60):
        if "Audio" not in a and params[a]: print("OTHER", a, n, params[a].most_common(14))
    print("AWAKE", sum(1 for _, k, d in all_.values() if k == "effect" and any(s.get("awake") for s in d["sounds"].values())))
