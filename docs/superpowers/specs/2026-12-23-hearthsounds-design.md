# Hearthsounds design

Approved by the owner on December 23, 2026. Mockups and the original write-up are in the owner's Claude account.

## What it is

A free, unofficial Android app for Hearthstone players. Art comes first: browse a set's card art, open a card to see it large and hear its sounds, and send a sound to a friend.

## Rules

- Native Material 3, Android's standard font, light and dark. Colors come from Blizzard's card library: deep red, parchment, gold, mana blue. Don't copy Blizzard's own buttons, frames, lettering or logo.
- Library: one set at a time. Large art or compact list. Filters: mana, type, rarity. "All cards" searches everything.
- Classes: a row of tabs with the face of each class's first hero. The first page has all classes, each under a heading that stays on screen, and every class has a page of its own. A tap or a swipe sideways turns the page. Search and filters work within the page. (Since December 24. Before, there were only small headings and a class filter.)
- Order: the nine that Blizzard's own card library has, always within a class. Lowest mana comes first unless the person picks another, and the app remembers it. Cards without the number come last. When the order is by attack or health, the cards show that number instead of their mana.
- How much to show: the app asks when it first opens, and the About page has the same choice. "Art only" is the app as it was before. "All the details" adds a card's text, mana, attack, health and types, puts the numbers on the pictures in the library, and has the golden and signature versions of the art on a card's page. (Since December 25. See `2026-12-25-details-and-golden-art-design.md`.)
- Sounds appear only on a card's own page, never in the library.
- Each sound has a waveform drawn from the real audio, a play button and a share button. Starting one sound stops the last.
- Sharing hands a file to Android's share menu: a square MP4 clip with the art, or an M4A sound file. "Save to phone" puts the M4A in Music.
- Tapping a card's art opens it full screen with zoom.
- Free, no ads, no accounts. A short notice below every list of cards and every card says that the app is unofficial and that the content belongs to Blizzard. The About page says it in full, with Blizzard's own trademark wording and the data sources.

## Data

A script turns public card data into one small index file, and the app reads only that file.

| Piece | Source | State on December 23, 2026 |
|---|---|---|
| Cards | HearthstoneJSON | 8,342 collectible cards. Free to use. |
| Art | HearthstoneJSON | 512 px. Newer cards have white bars at the sides, which the app trims. |
| Which sounds belong to a card | Firestone's card file | Good for older sets. Missing for 132 of the 135 cards in the newest set. |
| Sound files | Firestone's file server | Works, but no stated terms. Test builds only until someone gives permission. |

Since December 24 the last two rows come from the game itself: see `2026-12-24-game-sounds-design.md`. Nothing uses Firestone any more.

The owner has asked wiki.gg, which hosts the Hearthstone Wiki, whether the app may load its sound files. Nothing may use the wiki until they answer.

## Not in version 1

Battlegrounds, tokens, other languages, favorites, accounts, in-app messages, iPhone.

## Approaches

| Approach | Good | Bad |
|---|---|---|
| Small index made by a script (chosen) | Small download, and a source can be swapped without touching the app | One more thing to maintain |
| App reads the source directly | Least to build | 43 MB file, and any change breaks installed copies |
| Extract sounds from the game | No outside source | Needs a game install and hosting Blizzard's audio |
