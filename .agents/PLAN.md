# Plan

Manager: Claude

## Goal

A free, unofficial Android app for browsing Hearthstone card art, hearing each card's sounds and sharing them. Design: `docs/superpowers/specs/2026-12-23-hearthsounds-design.md`, for the sounds `docs/superpowers/specs/2026-12-24-game-sounds-design.md`, for golden art `docs/superpowers/specs/2026-12-25-details-and-golden-art-design.md`, for whole cards `docs/superpowers/specs/2026-12-25-whole-cards-design.md`, for diamond cards `docs/superpowers/specs/2026-12-25-diamond-cards-design.md`, and for how a card lands on its page `docs/superpowers/specs/2026-12-25-card-landing-design.md`. First build: `docs/superpowers/plans/2026-12-23-first-build.md`.

## Out of scope

Battlegrounds, tokens, other languages, favorites, accounts, in-app messages, an app for iPhone.

## Decisions

Newest first, with the reason, so nobody reopens them by accident.

- Only minions and locations slam, because the game doesn't put anything else on its board. Whole cards lie on the board that came with their set, by day and by night: the owner didn't like the dust on a dark page. A new set needs its board in `tools/sets.json`, or it gets the first one.
- Spells have a sound "Cast" that is put together like the game does it, with every whoosh and bang at its time. It also plays when a spell opens, under the same switch as the entrances of minions.
- A card that is played to become another hero also has the view "Hero", with the frame that heroes have on the board and the card's own art.
- The website is made from the same code as the app, with Compose Multiplatform. The owner wants both to stay in sync by themselves, and a second set of screens would have to be changed by hand every time. What both need goes into `shared`.
- The website gets the game's files and the art through a relay of ours (`relay/`), because their servers don't let web pages read them. It only passes them on. Where the website and its relay will run isn't decided. Cloudflare's free plan would do for both (100,000 files a day through the relay), but the owner needs an account there and hasn't said yes.
- A card from the library slams down on its page like a minion in the game, and its music and voice can be heard then. The owner wanted both, with a way to turn them off, so there is a switch for each. Only whole cards do this, so nothing changes with "Art only".
- The app and the README say that none of the art or sounds are hosted by us. That is only true as long as nothing of Blizzard's is in this repo, so change those texts if T04 is ever needed.
- The app paints the scenes on diamond cards itself too, with OpenGL. Films of them would have to be made and kept in this repo, and they are Blizzard's art.
- The app paints whole cards itself, normal and golden, from the game's own frames, icons and fonts on Blizzard's server. There are no pictures of newer golden cards anywhere, and ready-made normal ones would be ten times as much to download. HearthstoneJSON's pictures are only for when that fails.
- Blizzard's card library and news are only for checking how a card should look. Neither the app nor the lists use their pictures.
- The app draws golden and signature art itself, because there is no picture or film of it to download. The game has a picture for each card with parts missing, and layers that move over it. The list says how to draw each one, the app gets the textures from Blizzard's server, and a small program (AGSL) puts them together. Android can only run that since version 13, so older phones just don't offer these versions.
- The app asks once how much to show, "Art only" or "All the details". The owner wants the app as it was to stay the simple choice, so what is new goes into the details. With them, the library shows whole cards instead of art. The choice can be changed in the settings.
- Everything about sounds comes from the game's own files on Blizzard's download server: which card they belong to when the list is made, and each sound when someone opens a card. The owner wanted nothing of Firestone's left in the project, so there is no backup. If this becomes a problem, we host the sounds ourselves on GitHub (T04). Blizzard hasn't given permission. The owner knows it and won't ask for now. Instead the app says in plain sight that it is a fan app and that the content is Blizzard's.
- The sounds aren't kept in a private repo. The app couldn't read one without a password that anyone could take out of it, and CI can unpack the sounds again in about two minutes.
- Don't use the Hearthstone Wiki (wiki.gg) for anything until its host answers the owner's message.
- No Blizzard art, sounds or logos in this repo. They load at run time.
- The app reads one index file made by `tools/build_index.py`, so changing a data source never touches app code. One is inside the app. The "Card list" job publishes newer ones on the `card-list` branch, and the app picks them up when it opens. An app only asks for the layout that it can read, which is the number in `index-6.json.gz`. How to draw golden and signature art is in a file for each set, how to draw whole cards in `frames.json`, and the scenes on diamond cards in `diamonds.json`. They are in `art-6` next to it and in `assets/art` in the app. The list has a mark (SHA-1) for each of these files, so the app notices when the one it has isn't the right one. Raise `SCHEMA` in that script if the layout changes in a way that installed apps can't read, or if the app starts to need something that older lists don't have. Once the app is released, also keep publishing the old layout for a while.
- Android's standard font and stock Material 3. The owner tried a decorated look and turned it down.
- The name "Hearthsounds" is a placeholder. It lives only in `strings.xml`.

- The `android-app-build` skill describes a log viewer that isn't copied here. It is GPL-3.0 code and this app doesn't need it.

## Lessons

- Blizzard's download server hands out the game's files one by one, and any part of a file, so nothing needs an emulator or an installed game. In CI, reading the 2 GB with sounds takes two to three minutes, once per game version.
- A whole card comes from a "prefab", a tree of things with meshes and materials. `tools/card_frames.py` explains how the tools read it. The numbers of the prefabs are in `tools/game_frames.py`. If one is missing after an update of the game, look for a new prefab of the same name (`Card_Hand_Ally`, `Card_Hand_Ability_Premium` and so on) in the manifest.
- The scene on a diamond card is a prefab too, but numbers in the game's newer files can stand for several things in one file. `Parts.numbered` picks the one with the right kind. `tools/diamond_models.py` explains the rest.
- Thirteen of the oldest scenes on diamond cards are run by a state machine (PlayMaker), and the others by a timeline. `tools/model_machine.py` and `tools/model_motion.py` explain them.
- The figures on diamond cards have no bones. A texture has the place of each point in every few frames ("VAT"). Its pixels are numbers, so it must not be smoothed or made smaller.
- The game changes some numbers of its texts for each language (`m_LocaleAdjustments`). Without them, the names of locations are too large.
- Only the front of a card has the texture of its class. The other parts keep the one from the prefab, even if it says another class.
- Blizzard's servers sometimes drop a connection right away. The next try works.
- Golden art comes from a "material" and an "animation" for each card. `tools/art_looks.py` explains what is in them, `Look.kt` what the numbers mean, and `LookShader.kt` writes the program that draws it. The textures lie in about 900 files with 7 GB, and the first 400 KB of each say where they are.
- The numbers of the game's drawing programs are only names. Two programs draw nearly all golden and signature art, and what they do was worked out from their compiled code.
- The game links cards to sounds by number, and `tools/card_links.py` explains how. Everything starts at two of its files: `asset_manifest.unity3d` says where each number is, and `dbf.unity3d` has the card tables.
- What a spell sounds like isn't linked to its card. It comes from inside the effect that the game shows (`m_SpellPath` in a card's definition), and `tools/spell_effects.py` follows that through time without showing it. 1,037 spells have one with sounds. The other 1,300 have none there, or a silent one.
- The game also stores a volume and a delay for each sound that plays together with others. Only the "Entrance" rows follow them, which are a card's voice and music together.
- What happens when a minion comes into play is in the prefabs `Card_Play_Ally_SummonIn`, `…_Medium_PM` and `…_Large_PM`: the fall and tilt is their clip `AllyInPlaySpawn`, and they have the dust, the thud and the shaking camera as well. `landing/Landing.kt` has these numbers.
- Android's `cameraDistance` of a layer counts in 72 pixels, whatever the phone's density is.
- The game's sounds are Vorbis without the header that describes the codes. The vgmstream project has a table of all of them, and 7 are enough for the cards. If the job prints "Unknown Vorbis header", look for a newer version of that table.
- `ByteBuffer.position()` and the like return a plain `Buffer` on Android, so chained calls that work on a desktop don't compile.
- GitHub stops scheduled jobs after 60 days without any activity in the repo. If the card list gets old, start the "Card list" job by hand.
- About three in four pictures from HearthstoneJSON have flat bars around them: mostly white, sometimes gray, black or colored, and old ones can be ragged. `ArtTrim` was tuned on 780 cards. 512 px is the largest size they have.
- Heroes and minions can share a name (Ragnaros the Firelord), so look cards up by id.

- With `mainClock.autoAdvance = false`, a Compose test can stop at any moment of an animation and take a real screenshot. `ArrivalTest` puts several next to each other. Compose's test rule doesn't know the phone's animation setting, so things move there even though CI has animations off.
- Android's `UiAutomation` remembers what it was told about the screen and often misses what changes just then. Call `refresh()` on every node before you look at it, like `MovingArtTest` does. Without that, a card that was there wasn't found in 24 of 60 tries.
- Compose's test clicks wait until the screen stops changing. While a sound plays that is only at its end, so tests tap with `input tap`.

## Build and check

- `python3 -m unittest discover -s tools` checks the tools. It needs only Python.
- The app needs a card list in `app/src/main/assets/index.json`. CI makes it on every build: `tools/game_sounds.py`, `tools/game_art.py`, `tools/game_frames.py` and `tools/diamond_models.py` read the game, and `tools/build_index.py` makes the list and the `art` folder next to it. To get one without reading 2 GB, take the published one: `mkdir -p app/src/main/assets && curl -s https://raw.githubusercontent.com/ih8legal/Hearthsounds/card-list/index-6.json.gz | gunzip > app/src/main/assets/index.json`. The app downloads what it needs of the `art` folder by itself.
- `./gradlew :app:testDebugUnitTest :app:assembleDebug` needs the Android SDK, so in most cloud sandboxes only CI can run it.
- CI also runs the app on an emulator and prints small screenshots into that step's log as base64 JPEGs, between SHOT-BEGIN and SHOT-END lines. Pictures whose name ends with "-large" are printed larger. After REPORT come measurements from the tests, such as how long the card list takes to load.

## Agents

| Agent | Smoke test passed | Notes (limits, reset time) |
|---|---|---|
| Claude | yes | Manager |
| Antigravity | yes | Free plan. Runs in Google's cloud, started by the owner at antigravity.google.com with the task's branch. How much it can do is counted per week. On December 26, 2026, that was enough for two steps of T11. |
| Codex | yes | Comments on pull requests can't start it at the moment, so the owner does, with the task's branch. It only has internet and can only build in an environment of Codex Cloud where that is switched on. |

## Tasks

Live status comes from `python3 .agents/relay.py status`, not this table.

| ID | Task | Depends on |
|---|---|---|
| T01 | First build. Merged as #1 | |
| T02 | Get sounds from Blizzard's server, publish the index twice a day and let the app fetch it. Merged as #3 | |
| T04 | Only if Blizzard's server becomes a problem: unpack the sounds and host them on GitHub. Suggested: a public repo with nothing else in it | The owner's word |
| T05 | Read which sound belongs to which card from the game too, so nothing depends on Firestone. Merged as #4 | T02 |
| T06 | Give each class its own page, add Blizzard's sort orders, and show the unofficial notice. Merged as #5 | |
| T07 | Let people choose between art only and all the details, with golden and signature art. Merged as #6 | |
| T08 | Show whole cards, normal and golden, in the library and on a card's page, and turn the About page into settings. In #7 | T07 |
| T09 | Show diamond cards with their moving scenes. Not the particles, and not the twelve heroes that have one. In #8 | T08 |
| T10 | Let a card slam down on its page like in the game, with dust, thud and entrance, and add "Entrance" as a sound. In #9 | T09 |
| T11 | The website: library, card pages with art, and sounds, from the same code as the app | T10 |
| T12 | The website: whole, golden, signature and diamond cards, and what happens when one is opened | T11 |
| T13 | The website: a layout for large screens, mouse and keyboard | T11 |
| T14 | Publish the website and its relay, and again after every change on `main`. Set a limit per visitor for the relay | T11, and the owner's word on where |
| T03 | Release build and signing | T01, the owner's signing secrets |
