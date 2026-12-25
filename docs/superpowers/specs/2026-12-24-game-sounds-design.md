# Sounds straight from the game's files

Approved by the owner on December 24, 2026, in two steps: first the sounds themselves, then which card they belong to. It replaces the last two rows of the table in the first design, and Firestone with them.

## What changes

Everything about sounds comes from the game's own files on Blizzard's download server, the one the game updates itself from. When you open a card, the app fetches that card's sounds from there. Nobody has to host any sounds. If Blizzard's server becomes a problem, we host them ourselves on GitHub.

## How it works

1. **Links.** A GitHub job reads the current Hearthstone version from Blizzard's server. Like the game does, it goes from a card to the card's definition, from there to a small file for each moment the card makes a sound, and from there to the clips.
2. **Places.** The same job notes where each clip sits: which file, which bytes, and how they are packed. It saves places, not sounds.
3. **Card list.** The links become the rows on a card's page, with a name such as "Attack" or "Play against Anduin". The places go in the same list. Both are stored as text that the app only sorts out when someone opens a card, because reading it all at the start takes noticeably longer.
4. **App.** To play a sound, the app asks the server for just those bytes, usually about 30 KB. It unwraps them, adds the Vorbis header that the game leaves out, and decodes the sound with Android's own decoder. The rest (waveform, playing, sharing) works as before.
5. **Fresh list.** The "Card list" job runs twice a day. When something changed, it publishes the new list on the `card-list` branch. The app looks there each time it opens, and downloads the list only if it is new.

`tools/card_links.py` explains how the game links cards to clips, and `tools/sound_places.py` explains the layers around a sound. `GameFiles.kt`, `GameSound.kt` and `PcmDecoder.kt` are the app's side.

## The rows on a page

- What belongs to one moment plays together, such as a voice over a roar. Music gets its own row.
- If the game picks one of several clips at random, each gets a numbered row.
- A line for a certain opponent says who: "Play against Anduin". It plays with the moment's other sounds, but instead of the usual line.
- What a hero says when a card is played is on both pages: the card's, under "What heroes say", and the hero's, under "When playing certain cards".
- Some lines are played by an animation, so nothing links to them, such as C'Thun's whispers. Their names start with the card's id, so they still get a row, "Special line". A card without any other sounds gets its effects and music that way too.

## When something goes wrong

| Problem | What happens |
|---|---|
| One of Blizzard's two servers doesn't have a file, or answers with something else | The app asks the other one. |
| A network blocks one of them | The first sounds can take five seconds longer. For the next five minutes the app asks the other one first. |
| A network blocks both | No sounds. Each row says so and can be tapped to try again. |
| A download is damaged | It can't be decoded, so it isn't kept and the next server is tried. |
| The game was updated an hour ago | A place never points at the wrong sound, because a file's address is made from its contents. If Blizzard has removed the old file, that sound is missing until the next list. |
| The job can't read the new version | New cards still go out, with the last known sounds. The run fails after that, so GitHub emails the owner. |
| The published list is broken | The app keeps the list it has. |

## Switching to our own copies

The list tells the app which servers to ask, which files are there, and where each sound is in them. So we can put files with just the card sounds on GitHub and publish a list that points there. Installed apps follow the next time they open, without an update. Two things to know: the server must be able to send part of a file, and the app expects a one-byte mark before every 64 KB, as in Blizzard's files.

## Numbers (Hearthstone 37.2.2)

| | From Firestone's links | From the game's own |
|---|---|---|
| Cards with sounds, of 7,306 | 5,793 | 5,833 |
| Rows | 46,566 | about 55,300 |
| Sounds in the list | 30,069, of which only Firestone had 749 | about 31,600 |
| The list, compressed | 1.1 MB | 1.2 MB |

- 41 cards have sounds now that had none, such as Jaina's first hero. One lost its own: Uldir Quarantine had four small effects that only their names gave away, in files that nothing else needs.
- About 1,470 cards have no sounds in the list, mostly spells. What the game does play for them comes from inside an animation, which the job doesn't read.
- The job reads about 2 GB and takes two to three minutes, once per game version.

## Still true

- Blizzard hasn't given permission. Its terms don't allow other programs to connect to its servers without approval, so it could object or block the app. The owner knows this.

## Approaches

| Approach | Good | Bad |
|---|---|---|
| Fetch each sound from Blizzard's server (chosen) | Nothing to host, always up to date, original quality | Depends on Blizzard allowing it, and on the format staying the same |
| Unpack all sounds and host them on GitHub (the fallback) | Doesn't depend on others' servers | Publishes about 1 GB of Blizzard's audio in the owner's name |
| Firestone's copies and links | Worked at first | Someone else's server, no stated terms, late with new sets |

For which card a sound belongs to:

| Approach | Good | Bad |
|---|---|---|
| Follow the game's own links (chosen) | Exactly what the game plays, and it says who a line is for | Three more kinds of game file to understand |
| Go by the clips' names | Needs only the clips | Shared sounds have no card in their name, and the names follow no fixed rules |
