# Plan

Manager: Claude

## Goal

A free, unofficial Android app for browsing Hearthstone card art, hearing each card's sounds and sharing them. Design: `docs/superpowers/specs/2026-12-23-hearthsounds-design.md`. First build: `docs/superpowers/plans/2026-12-23-first-build.md`.

## Out of scope

Battlegrounds, tokens, other languages, favorites, accounts, in-app messages, iPhone.

## Decisions

Newest first, with the reason, so nobody reopens them by accident.

- The sounds aren't kept in a private repo. The app couldn't read one without a password that anyone could take out of it, and CI can unpack the sounds again in about two minutes. Test builds stay on Firestone's server. Before a release the sounds need a public home of their own (T04), which the owner still has to choose.
- Don't use the Hearthstone Wiki (wiki.gg) for anything until its host answers the owner's message.
- Firestone's sound links are for test builds only. Nobody has given permission to release with them.
- No Blizzard art, sounds or logos in this repo. They load at run time.
- The app reads one index file made by `tools/build_index.py`, so changing a data source never touches app code. The file is inside the app for now, so people still need a new build until T02 is done.
- Android's standard font and stock Material 3. The owner tried a decorated look and turned it down.
- The name "Hearthsounds" is a placeholder. It lives only in `strings.xml`.

- The `android-app-build` skill describes a log viewer that isn't copied here. It is GPL-3.0 code and this app doesn't need it.

## Lessons

- Firestone's card file has no sound links for the newest set until some weeks after release, though the sound files are already on its server. `tools/game_sounds.py` fills the gap with the sounds' names from the game itself.
- Blizzard's download server hands out the game's files one by one, so nothing needs an emulator or an installed game. The game's own file list has scrambled names, so the names have to be read from the sound files (over 2 GB, about a minute in CI, once per game version).
- The game holds 28,209 of the 28,944 sound files the card list links to, about 1 GB. (Hearthstone 37.2.2, Dec 2026.)
- Voice files start with `VO` and are usually in `enUS/`; the rest are in `common/`. A few are in the other folder, so try both.
- About three in four pictures from HearthstoneJSON have flat bars around them: mostly white, sometimes gray, black or colored, and old ones can be ragged. `ArtTrim` was tuned on 780 cards. 512 px is the largest size they have.
- Heroes and minions can share a name (Ragnaros the Firelord), so look cards up by id.

- Compose's test clicks wait until the screen stops changing. While a sound plays that is only at its end, so tests tap with `input tap`.

## Build and check

- `python3 -m unittest discover -s tools` checks the index maker. It needs only Python.
- `python3 tools/build_index.py --out app/src/main/assets/index.json` makes the card list. The app won't show cards without it. CI does this on every build, and adds `--game-sounds` with the list from `tools/game_sounds.py`.
- `./gradlew :app:testDebugUnitTest :app:assembleDebug` needs the Android SDK, so in most cloud sandboxes only CI can run it.
- CI also runs the app on an emulator and prints small screenshots into that step's log as base64 JPEGs, between SHOT-BEGIN and SHOT-END lines.

## Agents

| Agent | Smoke test passed | Notes (limits, reset time) |
|---|---|---|
| Claude | yes | Manager |

## Tasks

Live status comes from `python3 .agents/relay.py status`, not this table.

| ID | Task | Depends on |
|---|---|---|
| T01 | First build. Merged as #1 | |
| T02 | Publish the index nightly and let the app fetch it | An agreed sound source |
| T04 | Unpack the sounds from the game and host them publicly. Suggested: a public repo with nothing else in it | The owner's choice of where |
| T03 | Release build and signing | T01, the owner's signing secrets |
