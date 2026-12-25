"""Scratch: when each of a card's sounds starts and how loud it is."""
from card_links import _clips, read_definition
from game_files import check, unpack
from unity_file import UnityFile
def lines(file, node, out):
    if isinstance(node, list): [lines(file, x, out) for x in node]
    elif isinstance(node, dict):
        s = node.get("m_AudioSource")
        if s and s["m_PathID"] and not s["m_FileID"]:
            a = file.tree(s["m_PathID"]); d = [t for t in file.parts(file.owner(s["m_PathID"])) if "m_RandomClips" in t]
            out.append((round(node.get("m_DelaySec", 0), 3), round(a["m_Volume"], 3), round(a["m_Pitch"], 3), [c[0] for c in _clips(d)], [round(d[0][k], 2) for k in ("m_RandomPitchMin", "m_RandomPitchMax", "m_RandomVolumeMin", "m_RandomVolumeMax")] if d else None, bool(node.get("m_TagRequirements")), node.get("m_CardId")))
        [lines(file, v, out) for v in node.values()]
def read(file, prefab):
    parts = file.parts(prefab); out = []
    for t in parts:
        if "m_CardSoundData" in t: lines(file, t, out)
    return any("m_MusicStingerData" in t for t in parts), out, [sorted(t)[:40] for t in parts if "m_CardSoundData" in t][:1]
def job(j):
    file, stored, numbers, unity = j; things = UnityFile(check(file, unpack(stored)), unity)
    return {n: read(things, things.inside[n]) for n in numbers if things.inside.get(n)}
