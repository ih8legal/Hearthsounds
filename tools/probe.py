"""Scratch: what the golden materials and their animations use, and the text of the two shaders on a Mac."""
import collections, json, re, sys, zlib
from card_links import number, read_manifest, read_tables
from game_files import Game, check, parse_install, unpack
from game_sounds import Reader
from unity_file import UnityFile

FIELDS = ["m_PortraitTexturePath", "m_GoldenPortraitTexturePath", "m_GoldenPortraitMaterialPath", "m_GoldenUberShaderAnimationPath",
          "m_SignaturePortraitTexturePath", "m_SignaturePortraitMaterialPath", "m_SignatureUberShaderAnimationPath"]


def definitions(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if "m_PlayEffectDef" in tree:
                out[n] = {k: number(tree.get(k)) for k in FIELDS if tree.get(k)}
    return out


def trees(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    return {n: things.tree(things.inside[n]) for n in numbers if things.inside.get(n)}


def element(e):
    """An animated number, without what is switched off."""
    out = {}
    if e["incrementingValue"]:
        out["inc"] = [e["incrementingElement"], e["incrementingSpeed"], e["incrementingLastValue"]]
    c = e["animationCurve"]
    if c["enabled"]:
        out["curve"] = {"keys": [[k["time"], k["value"], k["inSlope"], k["outSlope"], k.get("weightedMode"), k.get("inWeight"), k.get("outWeight")] for k in c["animationCurve"]["m_Curve"]],
                        "wrap": [c["animationCurve"]["m_PreInfinity"], c["animationCurve"]["m_PostInfinity"]], "speed": c["speed"], "scale": c["scale"], "offset": c["offset"]}
    r = e["randomAnimation"]
    if r["enabled"]:
        out["random"] = {k: v for k, v in r.items() if k not in ("enabled", "intensityCurve")} | {"curve": len(r["intensityCurve"]["m_Curve"])}
    if e["colorAnimation"]["enabled"]:
        out["color"] = e["colorAnimation"]
    return out


def main():
    game = Game()
    reader = Reader(game)
    cards, where = read_manifest(reader.one("asset_manifest.unity3d"))
    tables = read_tables(reader.one("dbf.unity3d"))
    cards = {card: n for card, n in cards.items() if card in tables.collectible}
    found = {}
    for _, part in reader.many("Card definitions", set(cards.values()), where, definitions):
        found |= part
    looks, moves = {}, {}
    for _, part in reader.many("Materials", {t[k] for t in found.values() for k in t if "Material" in k}, where, trees):
        looks |= part
    for _, part in reader.many("Animations", {t[k] for t in found.values() for k in t if "Animation" in k}, where, trees):
        moves |= part
    names = {7247280551388784969: "uber", 414888057257242881: "old"}
    keywords, textures = collections.Counter(), collections.Counter()
    for m in looks.values():
        kind = names.get(m["m_Shader"]["m_PathID"], "other")
        for k in m.get("m_ValidKeywords") or [""]:
            keywords[kind, k] += 1
        for k, v in m["m_SavedProperties"]["m_TexEnvs"]:
            if v["m_Texture"]["m_PathID"]:
                textures[kind, k, (v["m_Scale"]["x"], v["m_Scale"]["y"], v["m_Offset"]["x"], v["m_Offset"]["y"]) != (1, 1, 0, 0)] += 1
    print("KEYWORDS", sorted(keywords.items(), key=str))
    print("TEXTURES", sorted(textures.items(), key=str))
    print("ANIMATION FIELDS", sorted({k for t in moves.values() for k in t}), sorted({k for t in moves.values() for a in t["animations"] for k in a}))
    use = collections.Counter()
    for t in moves.values():
        for a in t["animations"]:
            for e in a["animationElement"]:
                for how in element(e):
                    use[a["materialPropertyName"], a["propertyType"], e["element"], how] += 1
    for key, n in sorted(use.items(), key=str):
        print("  USE", n, key)
    print("MATERIAL INDEX", collections.Counter(a["materialIndex"] for t in moves.values() for a in t["animations"]))
    for card in ("BE_012", "AV_100", "BE_005"):
        for field in ("m_GoldenUberShaderAnimationPath", "m_SignatureUberShaderAnimationPath"):
            t = moves.get(found[cards[card]].get(field))
            if t:
                print("MOVES", card, field, json.dumps({k: v for k, v in t.items() if k not in ("animations", "m_GameObject", "m_Script")}))
                for a in t["animations"]:
                    on = {e["element"]: element(e) for e in a["animationElement"] if element(e)}
                    print("   ", a["materialPropertyName"], a["propertyType"], a["materialIndex"], json.dumps(on))

    # The Mac's shaders
    build = game._config(game._build)
    tags, files = parse_install(unpack(game._item("data", build["install"].split()[1])))
    print("TAGS", sorted(tags))
    print("PLATFORM FOLDERS", collections.Counter("/".join(f[0].split("/")[:2]) for f in files if f[0].endswith(".unity3d")).most_common(8))


main()
