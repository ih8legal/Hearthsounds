package io.github.ih8legal.hearthsounds.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** The file made by tools/build_index.py. Field names must match it. */
@Serializable
data class CardIndex(
    val schema: Int,
    val built: String,
    val art: String,
    val voice: String,
    val effects: String,
    val ext: String,
    val groups: List<String>,
    val sets: List<CardSet>,
    val cards: List<Card>,
) {
    private val byId: Map<String, Card> by lazy { cards.associateBy { it.id } }

    fun card(id: String): Card? = byId[id]

    fun set(id: String): CardSet? = sets.firstOrNull { it.id == id }

    fun artUrl(cardId: String): String = art.replace("{id}", cardId)

    /** Where a sound file may be, most likely place first. */
    fun soundUrls(file: String): List<String> {
        val places = if (file.startsWith("VO", ignoreCase = true)) listOf(voice, effects) else listOf(effects, voice)
        return places.map { "$it$file$ext" }
    }
}

@Serializable
data class CardSet(
    val id: String,
    val name: String,
    val year: Int,
    val group: SetGroup,
    val count: Int,
)

@Serializable
enum class SetGroup {
    @SerialName("standard")
    STANDARD,

    @SerialName("wild")
    WILD,

    @SerialName("heroes")
    HEROES,
}

@Serializable
data class Card(
    val id: String,
    val name: String,
    val set: String,
    val classes: List<String>,
    val type: String,
    val rarity: String,
    val cost: Int? = null,
    val flavor: String? = null,
    val artist: String? = null,
    /** A reprint of a card that is also in the index under its first set. */
    val copy: Boolean = false,
    val sounds: List<CardSound> = emptyList(),
)

/** One row on a card's page. The files play together. */
@Serializable
data class CardSound(
    @SerialName("g") val group: Int,
    @SerialName("l") val label: String,
    @SerialName("f") val files: List<String>,
)
