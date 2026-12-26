---
id: T11
title: The app in a browser
agent: codex
status: working
---

# T11: The app in a browser

## What and why

The owner wrote: "I'd like for our app to work like the old hearthsfx site did on the web, keep our UI design but optimize for a web browser whether on screen or on mobile. And have our work in this app now and in the future be kept in sync automatically."

So there is one set of screens for both. What the app and the website share moves into the module `shared`, and only what talks to the phone or to the browser exists twice. CI builds both on every push, so nobody can change one and forget the other. New cards come from the same lists as before.

This task brings what the app has with "Art only" to the browser: the library, the card pages with their art, and the sounds. Not in this task: whole, golden, signature and diamond cards and the card slam (T12), a layout made for large screens (T13), and publishing the website (T14).

## What is there already

Everything below works and was tried in CI. An empty page with the app's colors opens in a browser.

| Where | What |
|---|---|
| `shared/` | The code for both. `commonMain` is for both, `androidMain` and `wasmJsMain` for what differs. `ui/Theme.kt` was moved there as an example. |
| `web/` | The website's `Main.kt` and `index.html` |
| `relay/relay.js` | Hands game files and art through to the website. Its top says which addresses it knows. `node --test relay/relay.test.mjs` tests it. |
| `relay/serve.mjs` | The website with its relay on your machine: `node relay/serve.mjs web/build/dist/wasmJs/productionExecutable` |
| `tools/ci/web.sh` | What the "web" job in CI runs: it builds the website, opens it in a browser, and prints screenshots into the log |
| `.agents/setup.sh` | Installs Java 21 and the Android SDK on a fresh machine. After it, `source .agents/env.sh`. |

`./gradlew :web:wasmJsBrowserDistribution :app:assembleDebug` builds both, in about five minutes the first time.

## Steps

Commit and push after each one. The Android app has to build after every step.

1. **Card list.** Done by CI. The job "build" makes the newest list, and `web.sh` puts it next to the page as `lists/index.json` and `lists/art/`. The page only has to load it from there. You don't need a list on your machine, and none belongs in the repo. Looking for a newer one at `PUBLISHED`, like `CardRepository` does, is a part of step 4.
2. **Move what needs no Android** to `shared/src/commonMain`, in the same packages. These have no Android or Java imports: `art/ArtList`, `ArtTrim`, `Look`, `LookShader`, `cards/CardFace`, `Lettering`, `WholeCard`, `data/CardIndex`, `Loads`, `Names`, `landing/Landing`, `models/ModelClock`, `ModelList`, `ModelProgram`, `share/FileNames`, `ui/ArtView`. These need a few lines of Java replaced: `art/TextureFormat`, `audio/GameSound`, `Pcm`, `cards/FrameList`, `data/GameFiles`, `Library`, `Lz4`.
3. **Texts and icons** become Compose resources in `shared/src/commonMain/composeResources`, so there is one `strings.xml`. The app's name is a placeholder and should stay in one place, although Android's manifest needs it too.
4. **Put the phone behind small interfaces**, and give each a half for Android and one for the browser:

   | What | Android, as it is now | Browser |
   |---|---|---|
   | Fetching (`GameServers`, `CardRepository`, `DrawingLists`, art) | OkHttp | `fetch`. Game files and art go through the relay, lists don't have to. |
   | Keeping files (`PartStore`, `SoundStore`, the saved list) | Files in the app's folder | The Cache API, so they are still there next time |
   | Settings (`LibraryViewModel`) | SharedPreferences | `localStorage` |
   | Decoding sounds (`PcmDecoder`) | MediaCodec | `decodeAudioData`. It needs a whole Ogg file, so put the packets from `GameSound` into Ogg pages. |
   | Playing (`SoundPlayer`) | MediaPlayer | Web Audio |
   | Sharing (`Sharing`) | Android's share sheet, and saving to the phone | `navigator.share` with a file where it exists, and a download everywhere |

5. **Move the screens** that "Art only" needs, and open them in `Main.kt`. They reach the app through `LocalContext` today. Use a composition local for that instead. What draws whole cards and moving art (`MovingArt`, `WholeCardImage`, `DiamondCard`, `Arrival` and everything below them) stays in `app` for now, and the shared screens get it through an interface that the website doesn't have yet. Until T12, the website doesn't ask "Art only" or "All the details" and doesn't show settings that do nothing.
6. **Behave like a website.** Each card has an address that can be sent to someone, such as `#card/EX1_298`. The browser's back button works. Everything can be reached and played with the keyboard. The page's title says which card is open.
7. **Screenshots.** Let `tools/ci/web_shots.mjs` show the library, a card's page, a search without results and a card's page while a sound plays, each on a phone and on a computer, once in light and once in dark.

## Traps

- Blizzard's servers and HearthstoneJSON's art server don't let web pages read their files (no `Access-Control-Allow-Origin`, and OPTIONS answers 403). That was checked on December 26, 2026. This is what the relay is for. `raw.githubusercontent.com` allows it.
- Compose Multiplatform 1.13.0 has the same Compose, Material 3, Navigation and Lifecycle as the app. Don't change versions without need.
- Compose resources only know `%1$s` and `%1$d` in texts. Ours also have `%1$,d`, and apostrophes written as `\'`. Compare every text on the website with the app.
- Browsers only play sound after a tap, and `decodeAudioData` can read Ogg Vorbis in Safari only since version 18.4. Show the app's usual error with "Try again" if it can't.
- A page has one thread. Sorting and searching 7,000 cards must not make it stutter, so measure it.
- `decodeFromStream`, `String.format`, `java.*` and `Dispatchers.IO` don't exist in `commonMain`. The published list is packed with gzip, and `DecompressionStream` can unpack it.
- What is `internal` in `shared` can't be seen from `app` or from its tests.

## Rules for this task

- Claude works on the app at the same time, mostly in `ui/Arrival.kt`, `ui/CardScreen.kt`, `landing/`, `audio/` and new files. Move files with `git mv`, in commits that change nothing else but what the move needs. Then git can put both together. Don't tidy up on the way.
- Don't merge or rebase. The manager does that.
- Don't change `.github/workflows`. If the job needs something else, change `tools/ci/web.sh` or write it under "Handoff".
- Nothing of Blizzard's goes into the repo: no art, sounds or logos, also not in tests.
- Don't publish the website anywhere.

## Done when

- [ ] The Android app does everything it did before: the jobs "build" and "on-device" are green, and their screenshots look the same
- [ ] The website has the library (sets, classes, search, filters, sort orders, grid and list), the card pages with art and facts, and the sounds, which play, pause and can be shared or saved
- [ ] It looks like the app in the same size, in light and in dark
- [ ] The notice about Blizzard is there. It says that the files come through our relay, which keeps none of them.
- [ ] The job "web" is green and prints the screenshots from step 7
- [ ] The texts, colors and sort orders exist only once

## Handoff

**Done:** steps 1, 2 and 3. Step 4 platform services are implemented and pushed. Android now builds successfully with the shared interfaces and adapters. The browser has Cache Storage-backed card/drawing lists, game ranges and decoded WAV sounds, Web Audio playback, Web Share/download support, and browser implementations of the shared platform interfaces.

**Build status:** the latest Android build job passed. The web compile exposed one missing little-endian 64-bit writer in the browser Ogg/Vorbis decoder; the local helper is prepared in the next fix commit. The on-device emulator suite is still running; wait for it before pushing another commit, because a new push cancels that job. The previous emulator attempt on the pre-adapter commit hit its 45-minute limit.

**Next step:** push the Ogg helper fix after the emulator job finishes, verify the browser build, then push the prepared shared UI and browser-navigation step.

**Tried and failed:** a local clone still fails because this environment cannot resolve `github.com`; use the GitHub connection to push and CI as the compiler.

**From the manager, December 26, 16:20 UTC:** the app's newest changes are merged into this branch, so start from the branch's files and not from copies made before that. What changed in the app: a card's views are pages that can be swiped (`CardScreen.kt`), the library starts with all cards, and the "All" page is one list without class headings (`ClassHeading`, `ClassSection` and `sections()` are gone, `Results` has `cards(page)` now). The Android app forgets the set, the search and the filters when it is opened again, and only keeps them if Android closed it in the background. In the browser that is `sessionStorage` instead of `localStorage`. The failed "on-device" run was a test that didn't wait long enough for a diamond card. That is fixed too. Your Ogg helper was pushed (2371758) and the "web" job was green, so the next step is the shared screens.

**Lesson for others:** none

A machine without internet, or with only GitHub's connector, is no reason to stop. Change the code, commit to this branch after each step, and say here that it wasn't built. CI builds and tests every push and puts the results on the pull request. The next session, or the manager, fixes what it finds.

## Log

- 2026-12-25 created for antigravity
- 2026-12-26 antigravity -> codex: Antigravity's free limit is used up
