# Whole cards

Asked for by the owner on December 25, 2026: "Can you add an option to show the card itself too, that would go with the everything else option set at startup, it would just set the default view to the card, then a view for the golden card and then the other art views as they are now, also work on adding the Diamond cards. The startup setting should be able to be changed from the apps settings later. This will also change the way cards are displayed on the main pages, cards instead of art."

## What people see

- **All the details**, in the library: whole cards instead of art. The list view still has a small piece of the art next to each name, because a whole card can't be read at that size.
- **All the details**, on a card's page: it opens on the card. Below it are the other views, in this order: golden card, art, golden art, signature art. A tap opens each of them full screen.
- **Art only** is as it was.
- The page behind the gear is the settings page now. The choice from the first start is on top, and what the app is about comes after it.
- Heroes that can't be played only have a frame around their picture, like in Blizzard's own card library. They have no golden card.
- Phones before Android 13 have whole cards, but no golden ones, like before.

## How whole cards are drawn

There are no pictures of today's golden cards to download, and the game has no pictures of cards at all. It puts each card together from meshes and textures: a body, a banner for the name, gems, a dragon. A tree of things (a "prefab") for every kind of card says where they go, and which ones a card only has sometimes.

1. `tools/game_frames.py` runs on GitHub when the game changes. It turns those trees into a list: what to paint, with which textures and colors, for which cards, and where the texts go. `tools/card_frames.py` explains it. No mesh, texture or font is saved, only where Blizzard's server keeps each one.
2. `tools/build_index.py` puts the list next to the ones for golden art, as `art/frames.json`.
3. `FrameList` and `CardFace` work out what one card has. `CardPictures` gets the parts from Blizzard's server and keeps them. The first card needs about 2.5 MB, and each class after that a quarter of one.
4. `CardPainter` paints the card with OpenGL, out of sight, as large as it is shown. `LetterPainter` writes with the game's fonts. `Lettering` breaks the lines the way the game does.
5. A golden card is painted with a hole where its art goes. The moving art that the app already had is drawn behind it.

If Blizzard's server or OpenGL doesn't work, the app shows the ready-made picture of the normal card from HearthstoneJSON.

## How we know that it's right

What the lists don't say was worked out by comparing with Blizzard's own card library, which has pictures of 6,500 normal and 1,400 older golden cards: how the paint programs mix colors, which parts have the color of the class, which class is on the left, and how texts are fitted. In the end, about 1 % of a card's pixels looked different, mostly at the edges of letters. Of 515 texts, 500 had the same lines and size. In most of the others Blizzard's picture has an older text.

Blizzard's library has no golden Death Knight card. The color of the ribbon on those is from a picture of a diamond one in [Blizzard's news](https://hearthstone.blizzard.com/en-us/news/24245219).

`WholeCardTest` draws cards of every kind and class on the emulator, and compares some with how they looked when someone checked them.

## Approaches

| Approach | Good | Bad |
|---|---|---|
| Paint them in the app from the game's files (chosen) | Every card, normal and golden, sharp at any size, little to download, new cards by themselves | The most work |
| Use HearthstoneJSON's ready-made pictures | Little work | No golden cards, about 150 KB for each small picture. It's what the app falls back on |
| Use the pictures from Blizzard's card library | Made by Blizzard | Golden ones only up to 2019, not meant for other apps |

## Left out

Whole signature cards: the owner asked for their art as it is now. The shine that moves over golden frames. Diamond cards are in `2026-12-25-diamond-cards-design.md`.
