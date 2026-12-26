# A card lands on its page

Asked for by the owner on December 25, 2026: "the card would keep in view and grow a little bigger and slam down onto the card info page in it's place just like it does in the real hearthstone game. You could add the same dust effect as in the game […] The entrance music and play sound would play simultaneously, with an option in settings to turn this off. I was thinking you could add the entrance music and voice together as another playable sound as well."

After a first try on a phone the owner added: heroes, spells and weapons must not slam, the dust needs something better than a dark page behind it ("maybe have a board like texture and colored background behind it no matter if it's in dark or light model"), and the card should wait a bit if its sound isn't loaded yet.

## What people see and hear

- A tap on a minion or a location in the library lifts it up. It grows on its way to its page, a bit larger than it will be there, and then it slams down flat. Dust comes out from under it.
- Other cards aren't put on the game's board, so they only go to their place, without dust, thud or shaking.
- Every whole card lies on a board of the game, the one that came with its set, or else the first one. It looks the same by day and by night. The dust stays on it.
- What a card costs decides how hard it lands. Up to 3 mana it is light. From 4 it is harder, and the page shakes a little. From 7 there is a lot of dust, the page shakes for longer, and glowing cracks stay in the board for a moment.
- The thud comes when the card hits the page, and its entrance starts at the same time: its music and its voice at once, or whichever of them it has.
- If the entrance isn't loaded yet, the card hangs in the air above its place until it is, but not for more than 1.2 seconds. A tap brings it down at once. A sound that is still missing half a second after the landing doesn't start by itself any more, because by then it seems to have nothing to do with it.
- A spell sounds like it does when it is cast: "Cast", first in the list of its sounds. The owner asked for that if it is possible.
- "Entrance" is also a sound of its own on the page, first in the list, for cards that have both. It can be played and shared like the others.
- In the settings, "When a card opens" has two switches, and both are on at first: "Slam it down on its page" for the way there, and "Play its entrance" for everything that can be heard, the thud as well. So the second one is enough to keep the app quiet. With "Art only" there is no whole card that could land, so none of this happens.
- Nothing flies while the phone's animations are switched off. The entrance still plays.
- It happens once. Coming back from the full screen doesn't start it again.

## Where the numbers come from

All of it is what the game does when a minion comes into play. `tools/game_frames.py` finds the textures of the dust, the cracks and the boards, and `tools/game_sounds.py` the three thuds. The rest is written down in `landing/Landing.kt`, because it hardly ever changes: how a minion falls and tilts, how much dust there is, how it spreads and fades, and how the camera shakes.

- Where the cheap, dearer and expensive minions begin (4 and 7 mana) is common knowledge and not in the files we read.
- The game's dust starts under a minion on the board, which is smaller than a card. Here it starts at the edge of the whole card and stays closer, because a phone has less room.
- The game says nowhere which board belongs to which card set, so `tools/sets.json` has that. Six sets have none, and neither have the core and the classic cards. The app shows the left half of the place for the minions, because there is nothing on it but ground.
- How long the card hangs in the air is our own choice.
- The game makes dust a little darker than its texture. On our boards it can hardly be seen then, so here it is paler, and the boards are a bit darker.
- When each sound of a spell starts comes from the state machines of its effect: how long the one who casts it takes, how long a missile flies, and what happens where it hits. `tools/spell_effects.py` explains it. If an effect takes long to begin, the wait is cut to 1.5 seconds, because in a match most of it is over while you aim.
- The game keeps a wait and a volume for each sound that plays together with others. "Entrance" follows them, for the 804 cards of 1,096 that have any. A sound's file has nothing before its first tone, so if everything waits, the wait is left out.

## How it works

1. The library tells `AppRoot` where on the screen the card was that someone tapped. That makes an `Arrival`, which lives until the card's page closes.
2. The page opens right away, below the flying card. Its own card has its place, but can't be seen yet. `landingPlace` tells the `Arrival` where that is.
3. `FlyingCard` covers the whole app and shows the card on its way, with its shadow. `Flight` says where it is at a moment, and how high. Compose's camera makes the perspective.
4. When it has landed, the page's own card takes over in the same frame. `Dust` says where the clouds are, and they are drawn behind the card. The page shakes, and comes a bit closer while it does, so that nothing can be seen next to it.
5. `Thuds` keeps the three thuds ready, so they are in time. They can go together with a sound from `SoundPlayer`. The library loads them, the dust and the cracks ahead of time, about half a MB in all, and only once. A board comes with the first card of its set, about 170 KB.
6. While the card is on its way, `playEntrance` loads the parts of its sound at the same time and gets the player ready. Then it tells the `Arrival` that the card may land.

## Approaches

| Approach | Good | Bad |
|---|---|---|
| A card of its own above both screens (chosen) | It stays in view while one screen fades into the other, and can go beyond every edge | The page's card has to take over without anyone noticing |
| Compose's shared elements | Made for a picture that goes from one screen to another | They move in the plane. The rise, the tilt and the slam would have to be put on top anyway, and they are still marked as experimental |
| Turn the page's own card | No handing over | It would fade in together with its page, and so wouldn't stay in view |

For what is behind the dust, the owner saw mock-ups by day and by night: the set's board under the whole top of the page (chosen), the same board in a frame, a patch of it that fades out, and one board in the color of the card's class.

## Left out

- The ring of light around a minion.
- The entrances that the best cards have in the game, such as Ragnaros's fire. They are made of particles and scripts.
