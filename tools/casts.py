"""Scratch: what the effects of played spells are made of."""
import collections, json, time
from card_links import read_tables, number
from game_files import Game, check, unpack
from game_parts import Parts
from game_sounds import Reader
from unity_file import UnityFile
from plays import found_in

def survey(job):
    entry, stored, wanted, unity = job
    file = UnityFile(check(entry, unpack(stored)), unity); out = {}
    def cls(tree):
        s = tree["m_Script"]
        if s["m_FileID"]: return f"{file.outside[s['m_FileID'] - 1]}|{s['m_PathID']}"
        try: return file.tree(s["m_PathID"])["m_ClassName"]
        except Exception as e: return f"own|{s['m_PathID']}|{e}"[:60]
    for n in wanted:
        roots = [p for p in file.together.get(n, []) if file.kind(p) == "GameObject"]
        if not roots: continue
        c = {k: collections.Counter() for k in ("kinds", "actions", "scripts")}; todo, info, versions, globals_, audio, first = [(roots[-1], 0)], {}, set(), collections.Counter(), collections.Counter(), []
        while todo:
            place, d = todo.pop(); fields = file.tree(place)
            for part in (x["component"]["m_PathID"] for x in fields["m_Component"]):
                kind = file.kind(part); c["kinds"][kind] += 1
                if kind in ("Transform", "RectTransform"): todo += [(file.owner(ch["m_PathID"]), d + 1) for ch in file.tree(part)["m_Children"] if file.kind(ch["m_PathID"])]
                elif kind == "MonoBehaviour":
                    tree = file.tree(part); name = cls(tree); c["scripts"][name] += 1
                    if not d: first.append(name)
                    for k, v in tree.items():
                        if isinstance(v, dict) and v.get("m_Enabled") and "m_Prefab" in v: info[f"{name}.{k}"] = {a: b for a, b in v.items() if b not in (0, None, "", [], 0.0) and a != "m_Enabled"}
                    if isinstance(tree.get("fsm"), dict):
                        f = tree["fsm"]; versions.add(f.get("dataVersion")); globals_.update((d == 0, g["fsmEvent"]["name"]) for g in f.get("globalTransitions", []))
                        for state in f.get("states") or []:
                            for a, on in zip(state["actionData"]["actionNames"], state["actionData"]["actionEnabled"]):
                                if on: c["actions"][a.split(".")[-1]] += 1
                elif kind == "AudioSource":
                    tree = file.tree(part); audio["awake" if tree["m_PlayOnAwake"] else "asked"] += 1
        out[n] = {"name": file.tree(roots[-1])["m_Name"], "first": first, "info": info, "versions": sorted(map(str, versions)), "globals": sorted(k[1] for k in globals_ if k[0]), "audio": dict(audio), **{k: dict(v) for k, v in c.items()}}
    return out

def used(kinds):
    """{number of a play effect: [cards]}"""
    game = Game(); reader = Reader(game); parts = Parts(game, reader); file = reader.one("dbf.unity3d"); tables = read_tables(file)
    tags = {t["m_Name"]: next(r for r in t.values() if isinstance(r, list)) for t in file.scripts({"CARD", "CARD_TAG"})}
    ids = {c["m_ID"]: c["m_noteMiniGuid"] for c in tags["CARD"]}; kind = {ids[t["m_cardId"]]: t["m_tagValue"] for t in tags["CARD_TAG"] if t["m_tagId"] == 202 and t["m_cardId"] in ids}
    cards = {n: c for c, n in parts.cards.items() if c in tables.collectible}; use = collections.defaultdict(list); of = {}
    for _, defs in reader.many("Card definitions", set(cards), parts.where, found_in):
        for n, d in defs.items():
            for ref in d["uses"].get("m_PlayEffectDef.m_SpellPath", []): use[number(ref)].append(cards[n]); of[cards[n]] = kind.get(cards[n])
    return game, reader, parts, use, of

def main():
    t0 = time.time(); game, reader, parts, use, of = used(None)
    KIND = {3: "HERO", 4: "MINION", 5: "SPELL", 7: "WEAPON", 10: "HERO_POWER", 39: "LOCATION"}
    print("USES", len(use), collections.Counter(KIND.get(of[c], of[c]) for cards in use.values() for c in cards))
    spells = {n for n, cards in use.items() if any(KIND.get(of[c]) in ("SPELL", "HERO", "WEAPON", "LOCATION") for c in cards)}
    found = {}
    for f, got in reader.many("Effects", spells, parts.where, survey): found |= got
    print("READ", len(found), "of", len(spells), round(time.time() - t0), "s", flush=True)
    for k in ("kinds", "actions", "scripts"):
        total, per = collections.Counter(), collections.Counter()
        for d in found.values(): total.update(d[k]); per.update(d[k].keys())
        print("TOTAL", k, [(a, b, per[a]) for a, b in total.most_common(90)])
    print("FIRST", collections.Counter(" ".join(sorted(d["first"])) for d in found.values()).most_common(40))
    print("INFOS", collections.Counter(" ".join(sorted(d["info"])) for d in found.values()).most_common(60))
    print("VERSIONS", collections.Counter(" ".join(d["versions"]) for d in found.values()).most_common())
    print("GLOBALS", collections.Counter(" ".join(d["globals"]) for d in found.values()).most_common(40))
    print("AUDIO", sum(1 for d in found.values() if d["audio"].get("awake")), "with awake;", sum(1 for d in found.values() if any("Audio" in a for a in d["actions"])), "with audio actions;", sum(1 for d in found.values() if d["info"]), "with infos")
    for n, d in list(found.items())[:400:40]: print("ONE", d["name"], use[n][:4], json.dumps(d["info"])[:700])
