package io.github.ih8legal.hearthsounds.cards

import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.Names

/** What is on a card, in the words of the [FrameList]. */
class CardFace(
    /** Which frame it has: its type, or [PORTRAIT], or [TOKEN]. */
    val kind: String,
    val has: Set<String>,
    /** One class, or two from left to right. */
    val classes: List<String>,
    val rarity: String,
    val mark: Int?,
    val faction: String?,
    /** Such as Blood, Blood and Frost. */
    val runes: List<String>,
    /** What it says, by the names of the frame's texts. */
    val texts: Map<String, String>,
) {
    companion object {
        /** The kind of frame that heroes have on the game's board. */
        const val PORTRAIT = "SKIN"

        /** The same for minions. */
        const val TOKEN = "TOKEN"

        /** What a card has that shows a scene with a figure instead of its art. */
        const val MODEL = "model"
    }
}

/** Whether this is a hero that can't be played as a card. These only have a frame around their picture, which is never golden. */
val Card.isSkin: Boolean get() = set == "HERO_SKINS"

/** Whether someone who plays this card becomes another hero. */
val Card.becomesHero: Boolean get() = type == "HERO" && !isSkin

/** @param onBoard what it looks like once it was played. Only minions and heroes look different then. */
fun Card.face(
    look: CardLook,
    onBoard: Boolean = false,
): CardFace {
    val runes = runes.orEmpty().split(", ").filter(String::isNotEmpty).flatMap { rune -> List(rune.substringBefore(' ').toInt()) { rune.substringAfter(' ') } }
    // The game names its factions in capitals.
    val faction = look.traits.find { it == it.uppercase() }
    val types = kinds.map { if (it == "ALL") "All" else Names.of(Names.kinds, it) }
    val spell = type == "SPELL"
    val numbers = mapOf("cost" to cost, "attack" to attack, "health" to health, "armor" to armor).filterValues { it != null }
    // Of these and of cards without a class there is only a neutral version. This is what tells them apart.
    val several = classes.size > 2
    val has =
        buildSet {
            addAll(look.traits)
            addAll(numbers.keys)
            add(if (rarity == "FREE") "no gem" else "gem")
            if (faction != null) add("faction")
            if (runes.isNotEmpty()) addAll(listOf("runes", "${runes.size} runes"))
            if (several) add("classes")
            if (spell) {
                add(if (types.isEmpty()) "no school" else "school")
            } else if (types.isNotEmpty()) {
                add(if (types.size == 1) "kind" else "kinds")
            }
        }
    return CardFace(
        kind =
            when {
                isSkin || (onBoard && type == "HERO") -> CardFace.PORTRAIT
                onBoard && type == "MINION" -> CardFace.TOKEN
                else -> type
            },
        has = has,
        classes = if (several) listOf("NEUTRAL") else classes,
        rarity = rarity,
        mark = look.mark,
        faction = faction,
        runes = runes,
        texts =
            numbers.mapValues { it.value.toString() } +
                listOf(
                    "name" to name,
                    "text" to text.orEmpty(),
                    (if (types.size < 2) "kind" else "kinds") to types.joinToString("\n"),
                ).filter { it.second.isNotEmpty() },
    )
}
