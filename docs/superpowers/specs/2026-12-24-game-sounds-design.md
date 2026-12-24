# Sounds straight from the game's files

Approved by the owner on December 24, 2026. It replaces the "Sound files" row of the first design.

## What changes

When you open a card, the app fetches that card's sounds from Blizzard's own download server, the one the game updates itself from. Nobody has to host any sounds. Firestone's copies stay as a backup in test versions. If Blizzard's server becomes a problem, we host the sounds ourselves on GitHub.

## How it works

1. **Card list.** A GitHub job reads the current Hearthstone version from Blizzard's server and notes where each sound sits: which file, which bytes, and how they are packed. It saves places, not sounds.
2. **App.** To play a sound, the app asks the server for just those bytes, usually about 30 KB. It unwraps them, adds the Vorbis header that the game leaves out, and decodes the sound with Android's own decoder. The rest (waveform, playing, sharing) works as before.
3. **Fresh list.** The "Card list" job runs twice a day. When something changed, it publishes the new list on the `card-list` branch. The app looks there each time it opens, and downloads the list only if it is new.

`tools/sound_places.py` explains the layers around a sound. `GameFiles.kt`, `GameSound.kt` and `PcmDecoder.kt` are the app's side.

## When something goes wrong

| Problem | What happens |
|---|---|
| Blizzard's server has no such file, or answers with something else | The app tries Blizzard's second server, then Firestone. |
| The network blocks Blizzard | The first sounds can take ten seconds longer. For the next five minutes the app asks Firestone first. |
| A download is damaged | It can't be decoded, so it isn't kept and the next server is tried. |
| The game was updated an hour ago | A place never points at the wrong sound, because a file's address is made from its contents. If Blizzard has removed the old file, Firestone fills in until the next list. |
| The job can't read the new version | New cards still go out, with the last known places. The run fails after that, so GitHub emails the owner. |
| The published list is broken | The app keeps the list it has. |

## Switching to our own copies

The list tells the app where to look: `game` for Blizzard's server, `voice`, `effects` and `ext` for whole sound files. Put the copies online, point those three at them, leave out `game` (`publish_list.sh` checks for it, so change that too) and publish. Installed apps follow the next time they open, without an update.

## Numbers (Hearthstone 37.2.2)

- 29,320 of the 30,069 sound files that cards use are in the game. The rest are old files that only Firestone still has. Without Firestone, 112 of the 5,793 cards with sounds would have none.
- The list grows from 0.65 to 1.1 MB (compressed).
- Reading the whole game (2.4 GB) takes the job about a minute, once per game version.

## Still true

- Which sounds belong to which card still comes from Firestone's card file, when the list is made. Only the newest cards are matched by name.
- Blizzard hasn't given permission. Its terms don't allow other programs to connect to its servers without approval, so it could object or block the app. The owner knows this.

## Approaches

| Approach | Good | Bad |
|---|---|---|
| Fetch each sound from Blizzard's server (chosen) | Nothing to host, always up to date, original quality | Depends on Blizzard allowing it, and on the format staying the same |
| Unpack all sounds and host them on GitHub (the fallback) | Doesn't depend on others' servers | Publishes about 1 GB of Blizzard's audio in the owner's name |
| Firestone's copies only | Already worked | Someone else's server, no stated terms, late with new sets |
