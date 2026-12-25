"""Scratch: how are the golden and signature versions of the art made?"""
import base64, collections, io, json, re, sys, traceback
from card_links import number, read_manifest, read_tables
from game_files import Game, check, unpack
from game_sounds import Reader
from unity_file import UnityFile

FIELDS = ["m_PortraitTexturePath", "m_GoldenPortraitTexturePath", "m_GoldenPortraitMaterialPath", "m_GoldenUberShaderAnimationPath",
          "m_SignaturePortraitTexturePath", "m_SignaturePortraitMaterialPath", "m_SignatureUberShaderAnimationPath", "m_DiamondPortraitTexturePath"]


def definitions(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        for tree in things.parts(things.inside[n]) if things.inside.get(n) else []:
            if "m_PlayEffectDef" in tree:
                out[n] = {k: number(tree.get(k)) for k in FIELDS if tree.get(k)}
    return out


def materials(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for n in numbers:
        place = things.inside.get(n)
        if place:
            t = things.tree(place)
            s = t["m_SavedProperties"]
            out[n] = {"name": t["m_Name"], "shader": t["m_Shader"]["m_PathID"], "keywords": t.get("m_ValidKeywords") or t.get("m_ShaderKeywords"),
                      "textures": {k: [v["m_Texture"]["m_FileID"], v["m_Texture"]["m_PathID"], v["m_Scale"], v["m_Offset"]] for k, v in s["m_TexEnvs"] if v["m_Texture"]["m_PathID"]},
                      "floats": dict(s["m_Floats"]), "colors": dict(s["m_Colors"])}
    return out


def shaders(job):
    file, stored, numbers, unity = job
    things = UnityFile(check(file, unpack(stored)), unity)
    out = {}
    for place in things.places("Shader"):
        try:
            out[place] = things.tree(place)["m_ParsedForm"]["m_Name"]
        except Exception as e:
            out[place] = repr(e)
    return out


def shot(name, image, width=400):
    image = image.convert("RGB")
    image.thumbnail((width, 2000))
    data = io.BytesIO()
    image.save(data, "JPEG", quality=80)
    text = base64.b64encode(data.getvalue()).decode()
    print("SHOT-BEGIN", name)
    for i in range(0, len(text), 2000):
        print(text[i:i + 2000])
    print("SHOT-END", flush=True)


def main():
    game = Game()
    reader = Reader(game)
    names = [f[0].rsplit("/", 1)[-1] for f in game.files]
    print("SHADER FILES", [(f[0], f[2]) for f in game.files if "shader" in f[0].lower()])
    cards, where = read_manifest(reader.one("asset_manifest.unity3d"))
    tables = read_tables(reader.one("dbf.unity3d"))
    cards = {card: n for card, n in cards.items() if card in tables.collectible}
    found = {}
    for _, part in reader.many("Card definitions", set(cards.values()), where, definitions):
        found |= part
    print("FILES BY KIND", collections.Counter(re.sub(r"-[0-9a-f]{8}-", "-X-", where.get(v, "?")) for t in found.values() for k, v in t.items() if "Texture" in k).most_common(30))
    looks = {}
    wanted = {t[k] for t in found.values() for k in ("m_GoldenPortraitMaterialPath", "m_SignaturePortraitMaterialPath") if k in t}
    for _, part in reader.many("Materials", wanted, where, materials):
        looks |= part
    kinds = {}
    for f in game.files:
        if "shader" in f[0].lower() and f[0].endswith(".unity3d"):
            things = reader.one(f[0].rsplit("/", 1)[-1])
            for place in things.places("Shader"):
                try:
                    kinds[place] = things.tree(place)["m_ParsedForm"]["m_Name"]
                except Exception as e:
                    kinds[place] = repr(e)[:80]
    print("SHADERS KNOWN", len(kinds))
    for field in ("m_GoldenPortraitMaterialPath", "m_SignaturePortraitMaterialPath"):
        count = collections.Counter()
        example = {}
        for card, n in cards.items():
            m = looks.get(found.get(n, {}).get(field))
            if m:
                key = kinds.get(m["shader"], m["shader"])
                count[key] += 1
                example.setdefault(key, card)
        print("SHADERS OF", field, sum(count.values()))
        for key, c in count.most_common(60):
            print("  SHADER", c, key, example[key])
    for card in ("EX1_298", "BE_012", "BE_005", "CS2_029", "AV_100", "EX1_116"):
        t = found.get(cards.get(card), {})
        for field in ("m_GoldenPortraitMaterialPath", "m_SignaturePortraitMaterialPath"):
            if t.get(field) in looks:
                print("MATERIAL", card, field, json.dumps(looks[t[field]]))
    texture_formats = collections.Counter()
    for card in ("BE_012", "BE_005", "AV_100", "EX1_298"):
        t = found.get(cards.get(card), {})
        for field in ("m_PortraitTexturePath", "m_GoldenPortraitTexturePath", "m_SignaturePortraitTexturePath", "m_DiamondPortraitTexturePath", "m_GoldenUberShaderAnimationPath"):
            n = t.get(field)
            if not n or n not in where:
                continue
            things = reader.one(where[n])
            thing = things._things[things.inside[n]]
            if thing.type.name == "Texture2D":
                tree = thing.read_typetree()
                print("TEXTURE", card, field, tree["m_Name"], tree["m_Width"], tree["m_Height"], tree["m_TextureFormat"], tree["m_MipCount"], tree["m_CompleteImageSize"], tree.get("m_StreamData"), where[n])
                shot(f"{card}-{field[2:12]}", thing.read().image)
            else:
                print("ANIMATION", card, thing.type.name, json.dumps(thing.read_typetree(), default=str)[:3000])


main()
