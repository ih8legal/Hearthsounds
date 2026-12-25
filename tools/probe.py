"""Scratch: the new parts of the lists, on the real game."""
import collections, json, subprocess, sys, time
import build_index as b
t = time.time(); subprocess.run([sys.executable, "tools/game_sounds.py", "--out", "/tmp/cache/sounds-s.json"], check=True); print("TOOK", round(time.time() - t))
subprocess.run([sys.executable, "tools/game_frames.py", "--out", "/tmp/cache/frames-s.json"], check=True)
f = json.load(open("/tmp/cache/frames-s.json")); print("DUST", f["dust"], f["textures"][f["dust"]], f["files"][f["textures"][f["dust"]][0]])
g = json.load(open("/tmp/cache/sounds-s.json")); print("LANDINGS", [g["sounds"].get(n) for n in g["landings"]]); print("STARTS", len(g["starts"]))
cards = [{"type": "MINION"} | c for c in b.fetch(b.CARDS_URL)]; s = b.Sounds(g, cards); n = collections.Counter(); size = 0; seen = []
moments = collections.Counter(m.split()[0] + (" " + m.split()[1] if m.startswith("music ") else "") for e in g["cards"].values() for m, _ in e); print("MOMENTS", {k: v for k, v in moments.items() if "music" in k})
for c in cards:
    rows = s.of(c); own = [r for r in rows if r[1].startswith("Entrance")]; n["rows"] += len(rows); n["entrances", len(own)] += 1; w = s.starts(c, rows); size += len(b.as_lines((k, *v) for k, v in w.items())); n["with starts"] += bool(w); n["music rows"] += sum(r[1].startswith("Music") for r in rows)
    if own and own[0][1] != "Entrance": print("ODD", c["id"], own)
    if own: n["files", len(own[0][2])] += 1
    if c["id"] in ("EX1_298", "EX1_562", "TIME_609", "ULD_003", "ICC_828", "EDR_000"): print("CARD", c["id"], c["name"], own, w)
    if c["type"] == "HERO" and own: seen.append(c["id"])
    if not own and any(r[1] == "Music" for r in rows) and any(r[1].startswith("Play") for r in rows): n["music and play but no entrance"] += 1; seen.append(c["id"]) if n["music and play but no entrance"] < 9 else 0
print("COUNT", dict((str(k), v) for k, v in n.items()), "bytes", size); print("SEEN", seen[:40])
