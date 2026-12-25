"""Scratch: what do the settings of the two golden shaders mean? Read their Android versions."""
import re, sys
import UnityPy
from game_files import Game, check, unpack


def main():
    game = Game().open("Android", "enUS", "Production", "astc")
    names = [f[0] for f in game.files]
    print("FILES", len(names), [n for n in names if "shader" in n.lower()][:20])
    from UnityPy.export import ShaderConverter
    for file in game.files:
        if not (file[0].startswith("Data/astc/") and "-shader-" in file[0]):
            continue
        env = UnityPy.load(game.read(file))
        for thing in env.objects:
            if thing.type.name != "Shader":
                continue
            shader = thing.read()
            name = shader.m_ParsedForm.m_Name
            if name not in ("Uber/UberGoldenCard", "Custom/Card/GoldenPortraitUber", "Custom/Card/Unlit_Portrait"):
                continue
            print("SHADER", name, file[0], thing.byte_size, "platforms", shader.platforms, flush=True)
            form = shader.m_ParsedForm
            print("PROPS", [(p.m_Name, p.m_Description, list(p.m_DefValue_0_ for _ in ()) ) for p in form.m_PropInfo.m_Props][:200])
            print("KEYWORDS", getattr(form, "m_KeywordNames", None))
            text = shader.export()
            text = text if isinstance(text, str) else text.decode(errors="replace")
            print("EXPORT", len(text))
            open(name.replace("/", "_") + ".txt", "w").write(text)
            # one part for each compiled variant
            parts = re.split(r"(?=SubProgram \")", text)
            print("PARTS", len(parts))
            seen = {}
            for part in parts:
                keys = re.search(r'Keywords \{([^}]*)\}', part)
                kind = re.match(r'SubProgram "([^"]*)"', part)
                k = (kind and kind.group(1).strip(), tuple(sorted(re.findall(r'"([^"]+)"', keys.group(1)))) if keys else ())
                seen.setdefault(k, part)
            print("VARIANTS", len(seen))
            for k in list(seen)[:400]:
                print("  V", k, len(seen[k]))
            print("HEAD-BEGIN"); print(parts[0][:9000]); print("HEAD-END")


main()
