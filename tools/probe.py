"""Scratch: what do the settings of the two golden shaders mean? Read their Android versions."""
import re, sys
import UnityPy
from game_files import Game, check, unpack


def main():
    import collections
    from game_files import parse_install
    game = Game()
    game.open("Production")
    build = game._config(game._build)
    tags, files = parse_install(unpack(game._item("data", build["install"].split()[1])))
    def of(i):
        return [t for t, bits in tags.items() if bits[i // 8] >> (7 - i % 8) & 1]
    print("ALL", len(files))
    for i, f in enumerate(files):
        if "shader" in f[0].lower() and f[0].endswith(".unity3d"):
            print("FILE", f[0], f[2], of(i))
    count = collections.Counter()
    for i, f in enumerate(files):
        if f[0].endswith(".unity3d"):
            count[f[0].split("/")[1] if f[0].count("/") > 1 else "", tuple(t for t in of(i) if t in ("Android", "iOS", "Windows", "OSX", "astc", "dxt", "etc1", "etc2", "Amazon", "Google", "OneStore", "CN"))] += 1
    print("COUNT", count.most_common(12))
    from UnityPy.export import ShaderConverter
    want = [f for f in files if f[0] == "Data/OSX/essential_base_global-shader-0.unity3d"]
    import UnityPy.config
    level = next(f for f in files if f[0].endswith("Hearthstone_Data/level0"))
    UnityPy.config.FALLBACK_UNITY_VERSION = re.search(rb"\d{4}\.\d+\.\d+[abfp]\d+", game.read(level)).group().decode()
    for file in want:
        env = UnityPy.load(game.read(file))
        for thing in env.objects:
            if thing.type.name != "Shader":
                continue
            shader = thing.read()
            name = shader.m_ParsedForm.m_Name
            if name not in ("Uber/UberGoldenCard", "Custom/Card/GoldenPortraitUber"):
                continue
            print("SHADER", name, thing.byte_size, "platforms", shader.platforms, flush=True)
            tree = thing.read_typetree()
            print("KEYS", [k for k in tree if k != "m_ParsedForm"], {k: tree[k] for k in ("offsets", "compressedLengths", "decompressedLengths", "platforms") if k in tree})
            print("KEYWORD NAMES", tree["m_ParsedForm"].get("m_KeywordNames"))
            import lz4.block
            blob = bytes(tree["compressedBlob"])
            for p, platform in enumerate(tree["platforms"]):
                if platform != 15:
                    continue
                def flat(x):
                    return x if isinstance(x, list) else [x]
                whole = b""
                for off, comp, size in zip(flat(tree["offsets"][p]), flat(tree["compressedLengths"][p]), flat(tree["decompressedLengths"][p])):
                    whole += lz4.block.decompress(blob[off:off + comp], uncompressed_size=size)
                sources = re.findall(rb"#ifdef VERTEX.*?#endif\s*#ifdef FRAGMENT.*?#endif(?=\n?\x00|\n[^ -~]|$)", whole, re.S)
                print("BLOB", len(whole), "SOURCES", len(sources), whole.count(b"#version"), whole.count(b"#ifdef VERTEX"))
                starts = [m.start() for m in re.finditer(rb"#ifdef VERTEX", whole)]
                texts = []
                for i, at in enumerate(starts):
                    end = starts[i + 1] if i + 1 < len(starts) else len(whole)
                    text = whole[at:end]
                    cut = re.search(rb"\x00\x00|[\x80-\xff]", text)
                    texts.append(text[:cut.start()] if cut else text)
                import collections
                def features(t):
                    return tuple(sorted(set(re.findall(rb"_Layer\d_(?:Flow|Distort|)Tex|_Fx\d_(?:FlowMap|Tex)|_MaskTex|_ShadowTex|_DebugMode", t[t.index(b"#ifdef FRAGMENT"):]))))
                kinds = collections.Counter(features(t) for t in texts)
                print("KINDS", len(kinds))
                for k, n in kinds.most_common(12):
                    print("   K", n, [x.decode() for x in k])
                def fragment(t):
                    return t[t.index(b"#ifdef FRAGMENT"):]
                def body(t):
                    return t[t.index(b"void main()"):]
                if name.startswith("Custom"):
                    done = set()
                    for t in texts:
                        f = body(fragment(t))
                        if f in done or len(f) < 900:
                            continue
                        done.add(f)
                        print("GLSL-BEGIN", name, "fragment", [x.decode() for x in features(t)]); print(f.decode()); print("GLSL-END")
                else:
                    small = [t for t in texts if b"_DebugMode" in t]
                    by = collections.defaultdict(list)
                    for t in small:
                        by[features(t)].append(t)
                    print("LENGTHS", {tuple(x.decode()[1:].replace("Layer", "L") for x in k if b"Layer" in x): sorted({len(body(fragment(t))) for t in v}) for k, v in by.items()})
                    want = [(b"_DebugMode", b"_Layer1_FlowTex", b"_Layer1_Tex", b"_Layer2_Tex", b"_Layer3_Tex", b"_MaskTex", b"_ShadowTex")]
                    def nearest(w):
                        return min(by, key=lambda k: len(set(k) ^ set(w)))
                    for w in want:
                        k = nearest(w)
                        done = set()
                        for t in by[k]:
                            f = body(fragment(t))
                            if f in done:
                                continue
                            done.add(f)
                            if len(done) == 1:
                                v = body(t[:t.index(b"#ifdef FRAGMENT")])
                                print("GLSL-BEGIN uber vertex", [x.decode() for x in k]); print(v.decode()); print("GLSL-END")
                            print("GLSL-BEGIN uber fragment", len(done), [x.decode() for x in k]); print(f.decode()); print("GLSL-END")


main()
