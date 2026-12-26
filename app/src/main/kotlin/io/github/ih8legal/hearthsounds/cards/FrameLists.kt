package io.github.ih8legal.hearthsounds.cards

import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingList
import io.github.ih8legal.hearthsounds.data.DrawingLists

/** The one that belongs to a card list. */
suspend fun DrawingLists<FrameList>.of(index: CardIndex): DrawingList<FrameList> = get("frames", index.frames, index.schema)
