# Diamond cards

Asked for by the owner on December 25, 2026: "also work on adding the Diamond cards". This is the second half of that request. The first is in `2026-12-25-whole-cards-design.md`.

## What people see

- 110 minions have one more view on their page, "Diamond card", right after the golden one. It has the diamond frame, and in it the small figure that moves and reaches over the frame, like in the game. A tap opens it full screen, where it goes on from the same moment.
- The normal card stays until everything is there. Most need about 3 MB, and the largest one 6 MB. What was loaded stays on the phone.
- It stands still while the phone's animations are switched off.
- Phones before Android 13 have it too, unlike golden cards.

## How it is drawn

A diamond card has no art. Its definition names a model instead (`m_DiamondModel`): a small scene of meshes with materials and an animation. In the game, a camera of its own takes a picture of that scene all the time, and the picture lies on a mesh in the card's frame.

1. `tools/diamond_models.py` runs on GitHub when the game changes. It turns each of those scenes into a list: what to paint, when, where and with what. It explains the list, and `tools/model_paints.py` explains the paints. What changes in most scenes is in a timeline (`tools/model_motion.py`). Thirteen of the oldest have a state machine instead (`tools/model_machine.py`), such as the one that moves the light in Murloc Holmes's magnifying glass and the one that splits Jandice in three. As before, no mesh or texture is saved, only where Blizzard's server keeps each one.
2. `tools/build_index.py` puts the list next to the others, as `art/diamonds.json`, and tells the app which cards have a scene.
3. `DiamondCards` loads what one card needs. `CardPictures` draws its frame in two pictures: what is behind the scene, and what covers it. Six of the oldest scenes don't fill the opening. Behind those is a painting in a corner of a texture (`m_DiamondPortraitTexturePath`), such as the steps of Stormwind behind Varian. The other scenes cover everything, up to a thin line at the edge that is black here.
4. `ModelProgram` puts an OpenGL program together for each thing in the scene, from the steps that its paint has. About ninety are enough for all cards. The figure's points don't have bones. Where they are in every few frames is in a texture, so the program looks there.
5. `DiamondStage` paints the scene and lays it between the two pictures of the frame, for every frame that the phone shows. `DiamondCard` gives it a part of the screen.
6. `ModelClock` says what moment it is. The first time a scene goes right through. After that its quiet part often comes again before the big moment does, with the number that the game has for that (65 %).

## How we know that it's right

Blizzard's card library has no diamond cards, but some of Blizzard's news do, for example [Stormwind](https://hearthstone.blizzard.com/en-us/news/23686106), [Alterac Valley](https://hearthstone.blizzard.com/en-us/news/23751630), [Sunken City](https://news.blizzard.com/en-us/article/23784367), [Castle Nathria](https://news.blizzard.com/en-us/article/23831402), [Lich King](https://news.blizzard.com/en-gb/article/23882861), [Titans](https://news.blizzard.com/en-gb/article/23973122), [Badlands](https://news.blizzard.com/en-us/article/24008692) and [Black Empire](https://hearthstone.blizzard.com/en-us/news/24297200). Our cards were compared with those. For all others, what the paint programs do was worked out from what their materials have, and every scene was looked at in four moments, on its card. `DiamondCardTest` tries every program on the emulator, and draws some cards.

- `m_DiamondPlaneRTT_CearColor` is not what can be seen behind a scene. The game fills the scene's picture with it, but see-through. It only gets into the edges, like the thin red line around the scene on Blizzard's picture of Rommath.
- The game lays that picture on the card as if its colors weren't mixed with their alpha yet. So a glow over the frame is much weaker than one over the figure. Blizzard's pictures of Rommath and Varian show it.
- Some cards have a mesh of their own for the opening (`m_DiamondPlaneRTT_Hand`). Two of them are left out. Isiset's would stretch her scene, which Blizzard's picture of her card doesn't show. Y'Shaarj's has no gap under the name, so a strip of his scene would hide half of the gem there. There is no picture of that card to compare with.
- Blizzard's pictures up to June 2026 have the kind of a minion in white. In the game's files it is dark blue on diamond cards by now, and the app goes by those.

## Approaches

| Approach | Good | Bad |
|---|---|---|
| Paint the scenes in the app from the game's files (chosen) | Every card, sharp, always moving, little to download, new cards by themselves | The most work |
| Make a film of each on GitHub, and let the app play it | Simple in the app | Blizzard's art would be in our repo, which the owner doesn't want. Hundreds of MB, and seams where a film starts again |
| Show a still picture | Little to draw | The figure's movement is what makes a diamond card |

## Left out

- Sparks, smoke and leaves that the game makes out of particles, and the glitter that wanders over the frame.
- How Sivara trembles for a second when she strikes.
- Twelve heroes with a scene. Theirs work differently.
- The other things that the game's golden looks can do in a scene, such as the flash of Endtime Murozond.
