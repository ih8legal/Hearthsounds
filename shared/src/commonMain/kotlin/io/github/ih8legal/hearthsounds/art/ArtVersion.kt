package io.github.ih8legal.hearthsounds.art

import io.github.ih8legal.hearthsounds.data.Card

/** The versions of a card. The names are the ones in the card list. */
enum class ArtVersion(
    val code: String,
) {
    NORMAL(""),
    GOLDEN("golden"),
    SIGNATURE("signature"),

    /** Has no art of its own, but a scene with a figure that moves. Only whole cards have it. */
    DIAMOND("diamond"),
    ;

    companion object {
        fun of(card: Card): List<ArtVersion> = entries.filter { it == NORMAL || it.code in card.versions }
    }
}
