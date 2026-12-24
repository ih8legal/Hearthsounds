# First build implementation plan

**Goal:** an installable Android app that browses real cards and art, plays sounds and shares them.

**Architecture:** `tools/build_index.py` makes `app/src/main/assets/index.json`. The Kotlin app parses it, shows it with Compose Material 3, and turns a card's OGG files into one WAV for playback, waveforms and sharing. CI makes the index, builds, and runs the app on an emulator.

**Spec:** `docs/superpowers/specs/2026-12-23-hearthsounds-design.md`

## Constraints

- Kotlin, Compose, Material 3 1.5.0. `minSdk` 30, `targetSdk` 36, `compileSdk` 37.1. AGP 9.5.3, Kotlin 2.5.0, Gradle 9.9.4, Java 21.
- Package `io.github.ih8legal.hearthsounds`. The app name lives only in `strings.xml`.
- No Blizzard art, audio or logos in the repo. Card art and sounds load at run time.
- Requests name the app in the User-Agent.

## Things likely to bite

- A sound file is missing or the phone is offline: the row says so and the rest of the page works.
- A card has no sounds: the page says so.
- Names with apostrophes or accents: "ghuun" finds "G'huun".
- Names with characters files can't have: the shared file's name is cleaned.
- Several layered files for one sound: they play and share as one.

## Tasks

- [x] 1. Index maker and tests. `build(cards, firestone, sets) -> dict`, `card_sounds(audio2, is_hero) -> list`. Labels, layers, random variants, duplicate cards, unknown sets.
- [x] 2. Library logic. `CardIndex.sections(setId, query, filters): List<ClassSection>`.
- [x] 3. Audio core. `PcmMixer.mix(List<Pcm>): Pcm`, `Waveform.peaks(Pcm, Int): FloatArray`, `WavWriter.write(Pcm, File)`.
- [x] 4. Art trimming. `ArtTrim.bounds(width, height, pixel): Bounds`.
- [x] 5. Sound loading and playback. `SoundStore.load(CardSound): LoadedSound`, `SoundPlayer.toggle(key, LoadedSound)`.
- [x] 6. Screens: library, set picker, filters, card page, full-screen art, about.
- [x] 7. Sharing: `SoundExporter.toM4a`, `ClipMaker.make`, save to phone.
- [x] 8. CI: index, unit tests, APK, emulator run with screenshots.

Later, once the sound source is agreed: publish the index nightly, let the app fetch it, and prepare a release.
