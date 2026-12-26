# Hearthsounds

A free, unofficial Android app for browsing Hearthstone cards and their art, hearing each card's sounds, and sending a clip to a friend.

Work in progress. Nothing is released yet, and the name may change.

## Try it

Every push builds a test version. Open the newest green run under [Actions](https://github.com/ih8legal/Hearthsounds/actions/workflows/build.yml), download `hearthsounds-apk`, unzip it and install the APK. It needs Android 11 or later.

## Where things come from

Card details and normal art: [HearthstoneJSON](https://hearthstonejson.com). Sounds, golden and signature art, the frames, icons and letters of whole cards, and the figures on diamond cards: the game's own files on Blizzard's download server. The app draws the cards itself. The table of Vorbis headers, which the game leaves out of its sounds: [vgmstream](https://github.com/vgmstream/vgmstream). The tool that reads the game's art files: [UnityPy](https://github.com/K0lb3/UnityPy).

## Unofficial

Hearthsounds is a fan project. It isn't affiliated with, sponsored by or endorsed by Blizzard Entertainment®. All card art, sounds, names and texts from Hearthstone® are © Blizzard Entertainment, Inc.

None of the art or sounds are hosted here. The app loads them from Blizzard's and HearthstoneJSON's servers. This repo only has a list of the cards, with their texts and with where their art and sounds are.

Hearthstone and Blizzard Entertainment are trademarks or registered trademarks of Blizzard Entertainment, Inc. in the U.S. and/or other countries.
