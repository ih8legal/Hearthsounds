package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.data.ALL_CARDS
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSet
import io.github.ih8legal.hearthsounds.data.CardSound
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.data.GameFiles
import io.github.ih8legal.hearthsounds.data.Names
import io.github.ih8legal.hearthsounds.data.SetGroup
import io.github.ih8legal.hearthsounds.data.matching
import io.github.ih8legal.hearthsounds.data.sections
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class LibraryTest {
    private val json = Json { ignoreUnknownKeys = true }

    private fun card(
        name: String,
        cost: Int?,
        vararg classes: String,
        set: String = "BE",
        type: String = "MINION",
        rarity: String = "RARE",
        copy: Boolean = false,
    ) = Card(name, name, set, classes.toList(), type, rarity, cost, copy = copy)

    private fun index(vararg cards: Card) =
        CardIndex(
            schema = 2,
            built = "2026-12-24",
            art = "https://art/{id}.webp",
            groups = listOf("Sounds"),
            sets = listOf(CardSet("BE", "Newest", 2026, SetGroup.STANDARD, cards.size)),
            cards = cards.toList(),
            game = GameFiles("37", emptyList(), emptyList(), emptyMap(), ""),
        )

    private fun names(
        index: CardIndex,
        set: String = "BE",
        query: String = "",
        filters: Filters = Filters(),
    ) = index.sections(set, query, filters).map { s -> s.classId to s.cards.map { it.name } }

    @Test
    fun `cards are grouped by class with the cheapest first`() {
        val index = index(card("Big", 7, "MAGE"), card("Bear", 3, "DRUID"), card("Small", 1, "MAGE"), card("Also", 1, "MAGE"))
        assertEquals(listOf("DRUID" to listOf("Bear"), "MAGE" to listOf("Also", "Small", "Big")), names(index))
    }

    @Test
    fun `heroes come after the cards that cost something`() {
        val index = index(card("Jaina", null, "MAGE", type = "HERO"), card("Big", 10, "MAGE"))
        assertEquals(listOf("MAGE" to listOf("Big", "Jaina")), names(index))
    }

    @Test
    fun `neutral comes last and an unknown class comes after it`() {
        val index = index(card("X", 1, "TINKER"), card("N", 1, "NEUTRAL"), card("W", 1, "WARRIOR"))
        assertEquals(listOf("WARRIOR", "NEUTRAL", "TINKER"), names(index).map { it.first })
        assertEquals("Tinker", Names.of(Names.classes, "TINKER"))
    }

    @Test
    fun `a card with two classes is in both sections but counted once`() {
        val index = index(card("Both", 2, "DRUID", "MAGE"))
        assertEquals(listOf("DRUID", "MAGE"), names(index).map { it.first })
        assertEquals(1, index.matching("BE", "", Filters()).size)
    }

    @Test
    fun `a class filter shows only that class's section`() {
        val index = index(card("Both", 2, "DRUID", "MAGE"), card("Other", 2, "ROGUE"))
        assertEquals(listOf("MAGE" to listOf("Both")), names(index, filters = Filters(classes = setOf("MAGE"))))
    }

    @Test
    fun `the top mana filter covers everything above it`() {
        val index = index(card("Ten", 10, "MAGE"), card("Twenty", 20, "MAGE"), card("Nine", 9, "MAGE"), card("None", null, "MAGE"))
        assertEquals(listOf("MAGE" to listOf("Ten", "Twenty")), names(index, filters = Filters(costs = setOf(10))))
    }

    @Test
    fun `filters combine`() {
        val index = index(card("A", 1, "MAGE", type = "SPELL"), card("B", 1, "MAGE", type = "SPELL", rarity = "EPIC"))
        val filters = Filters(types = setOf("SPELL"), rarities = setOf("EPIC"))
        assertEquals(listOf("MAGE" to listOf("B")), names(index, filters = filters))
    }

    @Test
    fun `search ignores apostrophes, accents, case and word order`() {
        val index = index(card("G'huun", 8, "MAGE"), card("Señor Knight Bear", 2, "MAGE"))
        assertEquals("G'huun", index.matching("BE", "ghuun", Filters()).single().name)
        assertEquals("G'huun", index.matching("BE", " G’HUUN ", Filters()).single().name)
        assertEquals("Señor Knight Bear", index.matching("BE", "bear senor", Filters()).single().name)
        assertEquals(2, index.matching("BE", "'", Filters()).size)
    }

    @Test
    fun `all cards leaves out reprints but their own set keeps them`() {
        val index = index(card("Leeroy", 5, "NEUTRAL", set = "LEGACY"), card("Leeroy again", 5, "NEUTRAL", set = "CORE", copy = true))
        assertEquals(1, index.matching(ALL_CARDS, "", Filters()).size)
        assertEquals(1, index.matching("CORE", "", Filters()).size)
    }

    @Test
    fun `the index file is read, with missing fields left empty`() {
        val text =
            """
            {"schema":2,"built":"2026-12-24","art":"a/{id}","groups":["Sounds"],
             "sets":[{"id":"BE","name":"Newest","year":2026,"group":"standard","count":1}],"later":true,
             "cards":[{"id":"BE_1","name":"A","set":"BE","classes":["MAGE"],"type":"SPELL","rarity":"EPIC",
                       "sounds":"0\tPlay\tVO_A\tRoar\n3\tStart of the game\tVO_B\nnonsense\n0\tNo file"},
                      {"id":"BE_2","name":"B","set":"BE","classes":["MAGE"],"type":"SPELL","rarity":"EPIC"}],
             "game":{"version":"37","servers":["https://one/"],"files":[{"key":"abcdef01","start":36}],
                     "headers":{"3605052372":"BXZvcmJpcw=="},"sounds":"Roar\t0 100 20\nVO_B with a space\t0 200 30 5 60 40 80"}}
            """.trimIndent()
        val index = json.decodeFromString(CardIndex.serializer(), text)
        val card = checkNotNull(index.card("BE_1"))
        assertNull(card.cost)
        val rows = listOf(CardSound(0, "Play", listOf("VO_A", "Roar")), CardSound(3, "Start of the game", listOf("VO_B")))
        assertEquals(rows, card.sounds)
        assertEquals(emptyList<CardSound>(), index.card("BE_2")?.sounds)
        assertEquals("a/BE_1", index.artUrl(card.id))
        assertEquals(SetGroup.STANDARD, index.set("BE")?.group)
        assertEquals(listOf(null, 137L..156L), card.sounds.first().files.map { index.game.place(it)?.range })
        assertEquals(237L..266L, index.game.place("VO_B with a space")?.range)
        assertEquals("\u0005vorbis", index.game.header(3605052372)?.decodeToString())
        assertNull(index.game.header(1))
    }
}
