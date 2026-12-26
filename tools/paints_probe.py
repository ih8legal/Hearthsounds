"""Scratch: what the unknown paint programs are told, and where they are used."""
import collections, json, multiprocessing, time, traceback
import survey_probe as S
import entrances as E
from card_links import read_tables
from diamond_models import Materials
from game_files import Game
from game_parts import Parts
from model_paints import is_known
from unity_file import Reader
def look(job):
    n, card = job; out = []; odd = collections.Counter()
    try:
        thing = S.P.numbered(n, "GameObject")
        if not thing: return out, odd
        name, root = thing; file = S.P.file(name); nodes = []; S.walk(file, root, nodes); mats = Materials(S.P)
        for path, place, t in nodes:
            for c in (c["component"]["m_PathID"] for c in t["m_Component"]):
                k = file.kind(c)
                if k not in ("MeshRenderer", "SkinnedMeshRenderer", "ParticleSystemRenderer", "TrailRenderer"): continue
                f = file.tree(c)
                for x in f["m_Materials"]:
                    m = S.P.follow(name, x)
                    if not m: continue
                    try: q = mats[m]
                    except ValueError:
                        tr = S.P.tree(m); r = tr["m_Shader"]; odd[(S.P.file(m[0]).outside[r["m_FileID"] - 1] if r["m_FileID"] else "own", r["m_PathID"], tr["m_Name"], k)] += 1; continue
                    if not is_known(q["shader"]):
                        out.append((q["shader"], card, path, bool(f["m_Enabled"]), bool(t["m_IsActive"]), k, q["tree"]["m_Name"], q["queue"], q["blend"], q["cull"], q["writes"], {a: b for a, b in q["floats"].items() if a in q["defaults"]}, {a: [round(v, 3) for v in b] for a, b in q["colors"].items() if a in q["defaults"]}, {a: S.P.tree(b[0])["m_Name"] for a, b in q["textures"].items() if a in q["empty"]}, sorted(q["keywords"])))
    except Exception: odd[traceback.format_exc()[-300:]] += 1
    finally:
        if len(S.P._files) > 25: S.P._files.clear()
    return out, odd
def main():
    t0 = time.time(); game = Game(); reader = Reader(game); parts = S.P = Parts(game, reader); collectible = read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: card for card, n in parts.cards.items() if card in collectible}; wanted = {}
    for _, found in reader.many("Card definitions", set(cards), parts.where, E.summons_in):
        for n, x in found.items(): wanted.setdefault(x, []).append(cards[n])
    jobs = sorted(((x, c[0]) for x, c in wanted.items()), key=lambda j: parts.where.get(j[0]) or "")
    with multiprocessing.get_context("fork").Pool(5) as pool: found = pool.map(look, jobs, chunksize=15)
    odd = sum((o for _, o in found), collections.Counter()); by = collections.defaultdict(list)
    for rows, _ in found:
        for r in rows: by[r[0]].append(r)
    print("TOOK", round(time.time() - t0)); print("NO PROGRAM", odd.most_common(60))
    for s, rows in sorted(by.items(), key=lambda z: -len({r[1] for r in z[1]})):
        print("==", s, len(rows), "in", len({r[1] for r in rows}), "on", collections.Counter(r[5] for r in rows).most_common(3), "active", sum(r[3] and r[4] for r in rows))
        seen = set()
        for r in rows:
            if r[6] in seen or len(seen) > (6 if "Lit" in s or s == "Standard" else 1): continue
            seen.add(r[6]); print("  ", r[1], r[2][-70:], "on" if r[3] and r[4] else "off", r[6], "queue", r[7], "blend", r[8], "cull", r[9], "writes", r[10], json.dumps(r[11]), json.dumps(r[12]), json.dumps(r[13]), r[14])
