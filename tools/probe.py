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
            print("SHADER", name, file[0], thing.byte_size, "platforms", shader.platforms, flush=True)
            try:
                text = shader.export()
            except Exception as e:
                print("NOPE", repr(e)[:300]); continue
            text = text if isinstance(text, str) else text.decode(errors="replace")
            parts = re.split(r'(?=SubProgram ")', text)
            seen = {}
            for part in parts[1:]:
                keys = re.search(r'Keywords \{([^}]*)\}', part)
                kind = re.match(r'SubProgram "([^"]*)"', part).group(1).strip()
                k = (kind, tuple(sorted(re.findall(r'"([^"]+)"', keys.group(1)))) if keys else ())
                seen.setdefault(k, part)
            print("EXPORT", len(text), "PARTS", len(parts), "VARIANTS", len(seen))
            for k in list(seen)[:60]:
                print("  V", k, len(seen[k]))
            print("HEAD-BEGIN " + name); print(parts[0][:7000]); print("HEAD-END")
            if parts[1:]:
                best = max(parts[1:], key=len)
                print("LONGEST-BEGIN " + name); print(best[:15000]); print("LONGEST-END")


main()
