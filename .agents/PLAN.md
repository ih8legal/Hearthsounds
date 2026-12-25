# Plan

Manager: Claude

## Goal

A free, unofficial Android app for browsing Hearthstone card art, hearing each card's sounds and sharing them. Design: `docs/superpowers/specs/2026-12-23-hearthsounds-design.md`, for the sounds `docs/superpowers/specs/2026-12-24-game-sounds-design.md`, and for golden art `docs/superpowers/specs/2026-12-25-details-and-golden-art-design.md`. First build: `docs/superpowers/plans/2026-12-23-first-build.md`.

## Out of scope

Battlegrounds, tokens, other languages, favorites, accounts, in-app messages, iPhone.

## Decisions

Newest first, with the reason, so nobody reopens them by accident.

- The app draws golden and signature art itself, because there is no picture or film of it to download. The game has a picture for each card with parts missing, and layers that move over it. The list says how to draw each one, the app gets the textures from Blizzard's server, and a small program (AGSL) puts them together. Android can only run that since version 13, so older phones just don't offer these versions. Diamond cards are 3D models in the game, so they are left out.
- The app asks once how much to show, "Art only" or "All the details". The owner wants the app as it was to stay the simple choice, so what is new goes into the details.
- Everything about sounds comes from the game's own files on Blizzard's download server: which card they belong to when the list is made, and each sound when someone opens a card. The owner wanted nothing of Firestone's left in the project, so there is no backup. If this becomes a problem, we host the sounds ourselves on GitHub (T04). Blizzard hasn't given permission. The owner knows it and won't ask for now. Instead the app says in plain sight that it is a fan app and that the content is Blizzard's.
- The sounds aren't kept in a private repo. The app couldn't read one without a password that anyone could take out of it, and CI can unpack the sounds again in about two minutes.
- Don't use the Hearthstone Wiki (wiki.gg) for anything until its host answers the owner's message.
- No Blizzard art, sounds or logos in this repo. They load at run time.
- The app reads one index file made by `tools/build_index.py`, so changing a data source never touches app code. One is inside the app. The "Card list" job publishes newer ones on the `card-list` branch, and the app picks them up when it opens. An app only asks for the layout that it can read, which is the number in `index-4.json.gz`. How to draw golden and signature art is in a file for each set, in `art-4` next to it and in `assets/art` in the app. The list has a mark (SHA-1) for each of these files, so the app notices when the one it has isn't the right one. Raise `SCHEMA` in that script if the layout changes in a way that installed apps can't read, or if the app starts to need something that older lists don't have. Once the app is released, also keep publishing the old layout for a while.
- Android's standard font and stock Material 3. The owner tried a decorated look and turned it down.
- The name "Hearthsounds" is a placeholder. It lives only in `strings.xml`.

- The `android-app-build` skill describes a log viewer that isn't copied here. It is GPL-3.0 code and this app doesn't need it.

## Lessons

- Blizzard's download server hands out the game's files one by one, and any part of a file, so nothing needs an emulator or an installed game. In CI, reading the 2 GB with sounds takes two to three minutes, once per game version.
- Golden art comes from a "material" and an "animation" for each card. `tools/art_looks.py` explains what is in them, `Look.kt` what the numbers mean, and `LookShader.kt` writes the program that draws it. The textures lie in about 900 files with 7 GB, and the first 400 KB of each say where they are.
- The numbers of the game's drawing programs are only names. Two programs draw nearly all golden and signature art, and what they do was worked out from their compiled code.
- The game links cards to sounds by number, and `tools/card_links.py` explains how. Everything starts at two of its files: `asset_manifest.unity3d` says where each number is, and `dbf.unity3d` has the card tables.
- About 1,470 cards have no linked sounds, mostly spells. What the game does play for them comes from inside an animation (`m_SpellPath` in a card's definition), which nothing here reads yet.
- The game also stores a volume and a delay for each sound that plays together with others. The app ignores both.
- The game's sounds are Vorbis without the header that describes the codes. The vgmstream project has a table of all of them, and 7 are enough for the cards. If the job prints "Unknown Vorbis header", look for a newer version of that table.
- `ByteBuffer.position()` and the like return a plain `Buffer` on Android, so chained calls that work on a desktop don't compile.
- GitHub stops scheduled jobs after 60 days without any activity in the repo. If the card list gets old, start the "Card list" job by hand.
- About three in four pictures from HearthstoneJSON have flat bars around them: mostly white, sometimes gray, black or colored, and old ones can be ragged. `ArtTrim` was tuned on 780 cards. 512 px is the largest size they have.
- Heroes and minions can share a name (Ragnaros the Firelord), so look cards up by id.

- Compose's test clicks wait until the screen stops changing. While a sound plays that is only at its end, so tests tap with `input tap`.

## Build and check

- `python3 -m unittest discover -s tools` checks the tools. It needs only Python.
- The app needs a card list in `app/src/main/assets/index.json`. CI makes it on every build: `tools/game_sounds.py` and `tools/game_art.py` read the game, and `tools/build_index.py` makes the list and the `art` folder next to it. To get one without reading 2 GB, take the published one: `mkdir -p app/src/main/assets && curl -s https://raw.githubusercontent.com/ih8legal/Hearthsounds/card-list/index-4.json.gz | gunzip > app/src/main/assets/index.json`. The app downloads what it needs of the `art` folder by itself.
- `./gradlew :app:testDebugUnitTest :app:assembleDebug` needs the Android SDK, so in most cloud sandboxes only CI can run it.
- CI also runs the app on an emulator and prints small screenshots into that step's log as base64 JPEGs, between SHOT-BEGIN and SHOT-END lines. After REPORT come measurements from the tests, such as how long the card list takes to load.

## Agents

| Agent | Smoke test passed | Notes (limits, reset time) |
|---|---|---|
| Claude | yes | Manager |

## Tasks

Live status comes from `python3 .agents/relay.py status`, not this table.

| ID | Task | Depends on |
|---|---|---|
| T01 | First build. Merged as #1 | |
| T02 | Get sounds from Blizzard's server, publish the index twice a day and let the app fetch it. Merged as #3 | |
| T04 | Only if Blizzard's server becomes a problem: unpack the sounds and host them on GitHub. Suggested: a public repo with nothing else in it | The owner's word |
| T05 | Read which sound belongs to which card from the game too, so nothing depends on Firestone. Merged as #4 | T02 |
| T06 | Give each class its own page, add Blizzard's sort orders, and show the unofficial notice. Merged as #5 | |
| T07 | Let people choose between art only and all the details, with golden and signature art. In #6 | |
| T03 | Release build and signing | T01, the owner's signing secrets |
