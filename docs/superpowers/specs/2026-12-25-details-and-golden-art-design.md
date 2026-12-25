# Details and golden art

Asked for by the owner on December 25, 2026: "an option to show more info from the cards, including the golden art or other versions, art only the current way as an option set on app first start."

## What people see

- When the app first opens, it asks: "Art only" or "All the details". Someone who had the app before is asked too. The About page has the same choice.
- **Art only** is the app as it was.
- **All the details**, on a card's page: a switch between the normal, golden and signature art, as far as the card has them. Below the name: mana, attack, and health, durability or armor, then the card's text. The facts at the end also say a minion's types, a spell's school and what runes a card needs.
- **All the details**, in the library: the numbers sit in the corners of each picture, where the game has them. The list also shows what each card does.
- Golden and signature art moves like in the game. It stands still if the phone's animations are switched off. The full screen shows the version that was chosen.
- Phones before Android 13 have the texts and numbers, but only the normal art.

## How golden art works

It isn't a picture or a film in the game. Every card has a main picture, often with parts missing, a mask that says where things may show, and small textures such as smoke, sparks or the missing arm. One of two programs of the game puts them together and moves them:

- newer cards have up to five layers, which are painted one after the other and can bend what is below them
- older cards have three or four effects, which are added up first

1. `tools/game_art.py` runs on GitHub when the game changes. It reads how each card's art is made and where each texture is. It saves no pictures.
2. `tools/build_index.py` writes that into one file for each set (9 MB for all of them, 2 MB packed), next to the card list. They are in the app, and newer ones are published with the list. The list has a mark for each file, so the app notices when the one it has isn't the right one.
3. When someone picks a golden or signature version, the app reads the set's file, gets the textures from Blizzard's server (about 750 KB for a card) and keeps them.
4. `LookShader` writes a program for that card in AGSL, Android's language for this, and works out where every layer is at each moment.

`LookTest` checks the numbers. `GameArtTest` draws eleven real cards on the emulator, which together use everything, and compares them with what a separate program made of the same files.

## Approaches

| Approach | Good | Bad |
|---|---|---|
| Draw it in the app from the game's files (chosen) | Moves, small downloads, nothing of Blizzard's to host | A lot to work out, needs Android 13 |
| Make films of the golden cards on GitHub and host those | Easy to show, works on every phone | Hosts Blizzard's art, about 8,900 films, and the owner decided against hosting |
| Take pictures from where the normal art comes from | Little work | HearthstoneJSON and Blizzard's own card library only have the normal art |

## Left out

Diamond cards, which are 3D models. The shine that golden frames have, because the app shows no frames. Clips to share with golden art in them: they still use the normal art.
