# Legendary minions come into play in their own way

Asked for by the owner on December 25, 2026: "Another good idea is to replicate the awesome entrance animations of the legendary cards, not all of them have them I don't think." And about hero cards: "I was thinking of having the animation transition to its hero form as in the game to complete the animation then fading away and being replaced by the card, Lord jaraxxus is a good example."

It builds on [how a card lands](2026-12-25-card-landing-design.md).

## What people see and hear

- A tap on a minion with an entrance of its own lifts its card up, like any other. Then the card vanishes, and the minion comes into play on the board like in the game: with its fire, water, tentacles or whatever it has, and at its size on the board. When that is over, the card grows out of the minion while the rest fades.
- Its music, voice and effects are heard at the moments when the game plays them. "Entrance" on the card's page has all of that too.
- While the entrance loads, the card hangs in the air for up to 3 seconds. If that isn't enough, it slams down like other minions do. The next time everything is there already.
- A tap skips the rest.
- A hero card turns around in the air and slams down as the hero. The hero stays for 1.6 seconds or until a tap, and then fades into the card.
- It is under the same switch as the slam. Without the phone's animations the card is just there.

## Where it comes from

The game has a prefab for each of these minions (`m_CustomSummonSpellPath` in the card's definition), usually called "…_CustomSummon". It holds meshes, particle systems and sounds. A PlayMaker machine says what happens when, mostly by starting a timeline that moves everything and swaps the minion in.

`tools/entrances.py` runs on GitHub when the game changes, and turns each prefab into a file for the app. It takes the machine and the timeline apart:

| Module | What it does |
|---|---|
| `entrance_show.py` | Plays the machine and the timeline: when each thing is there, where it is, and what moves it. It also follows the minion, which hangs on different things on its way. |
| `particles.py` | A particle system's numbers: how many, from where, how fast, how long, and how they look |
| `mesh_points.py` | The points of meshes that are held by bones |
| `model_paints.py` | What each material does, as the few steps that the app can mix. Diamond cards use the same. |
| `entrances.py` | Puts all of that into one file for each entrance, with the places of its textures and meshes on Blizzard's server |

There is no art in those files. The app gets textures and meshes from Blizzard's server when it needs them, like it does for diamond cards.

In the app, `entrances/` has what plays them. `Entrances` loads one, `EntranceShow` says what there is to paint at a moment, `ParticleCloud` moves the particles, and `EntranceStage` paints everything with OpenGL on a see-through part of the screen above the board. `ui/OwnEntrance.kt` connects that with the page.

## What we found out

- The game's camera is 32 units above its board, and the minion is 0.92 of the size that it was made with.
- A machine takes its first steps before any animation moves something. After it says that the minion has landed, the minion is at rest, whatever still moves its old place.
- Particles are random. They have the same seed each time here, so an entrance always looks the same.
- The app paints on something see-through, and not on the board itself. So everything also needs an alpha that says how much of the board it hides.
- `FX/CommonFX` is the program behind most of it. Its settings explain themselves, because the game keeps their descriptions. Three of them matter most: "Clamp UV", "Vertex Mask", which is a window that slides over a mesh, and the color of its edges.
- Hero cards, weapons and one spell have entrances too, but those aren't on the board of minions, so the app doesn't use them.

## Left out

- Entrances that take pictures of their own parts and show those on another part (`RenderToTexture`), such as Ragnaros and C'Thun. Their cards slam down like others.
- The light around things that shine very brightly, because that would need several more passes.
- How the other minions on the board react.

## Approaches

| Approach | Good | Bad |
|---|---|---|
| Play the game's own effects from their data (chosen) | They look like in the game, new ones come by themselves, and nothing of Blizzard's is in our repo | A lot to rebuild, and some look a bit different |
| Films of each entrance | Exactly like in the game | Blizzard's art would be in our repo or on our server, several hundred MB of it |
| A few effects of our own, by the kind of minion | Little to load | Not what makes the game's entrances special |
