"""Scratch: what the diamond cards' models are made of."""
import collections, json, sys
from game_files import Game, check, unpack
from game_sounds import Reader
from game_parts import Parts
from unity_file import UnityFile
from card_links import read_tables, number

def diamond_in(job):
    file, stored, numbers, unity = job; things = UnityFile(check(file, unpack(stored)), unity); out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if tree.get("m_DiamondModel"): out[n] = {k: v for k, v in tree.items() if "iamond" in k}
    return out

def main():
    game = Game(); reader = Reader(game); parts = Parts(game, reader)
    collectible = read_tables(reader.one("dbf.unity3d")).collectible
    cards = {n: c for c, n in parts.cards.items() if c in collectible}; found = {}
    for _, defs in reader.many("Card definitions", set(cards), parts._where, diamond_in): found |= {cards[n]: d for n, d in defs.items()}
    print("COUNT", len(found)); use = collections.Counter(k for d in found.values() for k, v in d.items() if v and v != {"m_FileID": 0, "m_PathID": 0}); print("USED", dict(use))
    first = sorted(found)[0]; print("ONE", first, json.dumps(found[first])[:1500])
    kinds, shaders, comps = collections.Counter(), collections.Counter(), collections.Counter(); shown = 0
    for card in sorted(found)[:: max(len(found) // 14, 1)]:
        thing = parts.numbered(number(found[card]["m_DiamondModel"]))
        if not thing: print("GONE", card); continue
        name = thing[0]; file = parts.file(name); lines = []; mine = collections.Counter()
        def walk(place, depth=0):
            fields = file.tree(place); about = []; below = []
            for c in (c["component"]["m_PathID"] for c in fields["m_Component"]):
                kind = file.kind(c); mine[kind] += 1
                if kind in ("Transform", "RectTransform"): below = [file.owner(x["m_PathID"]) for x in file.tree(c)["m_Children"]]; continue
                t = file.tree(c)
                if kind in ("MeshFilter", "SkinnedMeshRenderer"):
                    m = parts.follow(name, t["m_Mesh"])
                    if m: mt = parts.tree(m); about.append(f"{kind} {mt['m_Name']} {mt['m_VertexData']['m_VertexCount']}pts {sum(s['indexCount'] for s in mt['m_SubMeshes']) // 3}tri shapes={len(mt['m_Shapes']['channels'])} bones={len(t.get('m_Bones', []))}")
                if kind in ("MeshRenderer", "SkinnedMeshRenderer", "ParticleSystemRenderer"):
                    for r in t["m_Materials"]:
                        mat = parts.follow(name, r)
                        if mat: tr = parts.tree(mat); sh = parts.follow(mat[0], tr["m_Shader"]); sn = parts.tree(sh)["m_ParsedForm"]["m_Name"] if sh else None; shaders[sn] += 1; about.append(f"[{sn}] {[(k, ) for k, s in tr['m_SavedProperties']['m_TexEnvs'] if s['m_Texture']['m_PathID']]}")
                    if kind == "ParticleSystemRenderer": about.append("particles")
                if kind in ("Animator", "Animation"): about.append(f"{kind} {t.get('m_Controller') or t.get('m_Animations')}")
                if kind == "MonoBehaviour": s = parts.follow(name, t["m_Script"]); about.append("script " + (parts.tree(s)["m_ClassName"] if s else "?"))
            lines.append("  " * depth + fields["m_Name"] + ("" if fields["m_IsActive"] else " (off)") + " " + " | ".join(about))
            for b in below:
                if b: walk(b, depth + 1)
        try: walk(thing[1])
        except Exception as e: lines.append("ERROR " + repr(e))
        comps.update(k for k in mine); print("MODEL", card, found[card]["m_DiamondModel"], dict(mine), len(lines), "things")
        if shown < 3:
            for l in lines[:70]: print("TREE", l[:330])
            shown += 1
    print("SHADERS", shaders.most_common(40)); print("KINDS", comps)
if __name__ == "__main__": main()
