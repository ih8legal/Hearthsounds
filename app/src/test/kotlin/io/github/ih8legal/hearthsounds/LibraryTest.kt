package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.data.ALL_CARDS
import io.github.ih8legal.hearthsounds.data.ALL_CLASSES
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSet
import io.github.ih8legal.hearthsounds.data.CardSound
import io.github.ih8legal.hearthsounds.data.Filters
import io.github.ih8legal.hearthsounds.data.GameFiles
import io.github.ih8legal.hearthsounds.data.Names
import io.github.ih8legal.hearthsounds.data.SetGroup
import io.github.ih8legal.hearthsounds.data.Sort
import io.github.ih8legal.hearthsounds.data.SoundStart
import io.github.ih8legal.hearthsounds.data.Stat
import io.github.ih8legal.hearthsounds.data.classes
import io.github.ih8legal.hearthsounds.data.count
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
        attack: Int? = null,
        health: Int? = null,
    ) = Card(name, name, set, classes.toList(), type, rarity, cost, attack, health, copy = copy)

    private fun index(vararg cards: Card) =
        CardIndex(
            schema = 3,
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
        sort: Sort = Sort.MANA_UP,
    ) = index.sections(set, query, filters, sort).map { s -> s.classId to s.cards.map { it.name } }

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
    fun `a set has the classes of its own cards only`() {
        val index =
            index(
                card("N", 1, "NEUTRAL"),
                card("Both", 2, "MAGE", "DRUID"),
                card("Old", 2, "ROGUE", set = "LEGACY"),
                card("Copy", 2, "WARRIOR", set = "CORE", copy = true),
            )
        assertEquals(listOf("DRUID", "MAGE", "NEUTRAL"), index.classes("BE"))
        assertEquals(listOf("DRUID", "MAGE", "ROGUE", "NEUTRAL"), index.classes(ALL_CARDS))
        assertEquals(listOf("WARRIOR"), index.classes("CORE"))
        assertEquals(listOf(2, 1, 0), listOf(ALL_CLASSES, "MAGE", "ROGUE").map { index.count("BE", it) })
        assertEquals(3, index.count(ALL_CARDS, ALL_CLASSES))
    }

    @Test
    fun `cards are sorted within their class`() {
        val index =
            index(
                card("Newest", 4, "MAGE", attack = 4, health = 5),
                card("Spell", 0, "MAGE", type = "SPELL"),
                card("Élan", 2, "MAGE", attack = 0, health = 7),
                card("\"Big\"", 9, "MAGE", attack = 12, health = 1),
                card("Hero", null, "MAGE", type = "HERO"),
                card("Dear", 5, "MAGE", attack = 4, health = 5),
            )

        fun sorted(sort: Sort) = names(index, sort = sort).single().second.joinToString()
        assertEquals("Spell, Élan, Newest, Dear, \"Big\", Hero", sorted(Sort.MANA_UP))
        assertEquals("\"Big\", Dear, Newest, Élan, Spell, Hero", sorted(Sort.MANA_DOWN))
        assertEquals("\"Big\", Dear, Élan, Hero, Newest, Spell", sorted(Sort.NAME_UP))
        assertEquals("Spell, Newest, Hero, Élan, Dear, \"Big\"", sorted(Sort.NAME_DOWN))
        assertEquals("Élan, Newest, Dear, \"Big\", Spell, Hero", sorted(Sort.ATTACK_UP))
        assertEquals("\"Big\", Newest, Dear, Élan, Spell, Hero", sorted(Sort.ATTACK_DOWN))
        assertEquals("\"Big\", Newest, Dear, Élan, Spell, Hero", sorted(Sort.HEALTH_UP))
        assertEquals("Élan, Newest, Dear, \"Big\", Spell, Hero", sorted(Sort.HEALTH_DOWN))
        assertEquals("Newest, Spell, Élan, \"Big\", Hero, Dear", sorted(Sort.NEWEST))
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
            {"schema":3,"built":"2026-12-24","art":"a/{id}","groups":["Sounds"],
             "sets":[{"id":"BE","name":"Newest","year":2026,"group":"standard","count":1}],"later":true,
             "cards":[{"id":"BE_1","name":"A","set":"BE","classes":["MAGE"],"type":"SPELL","rarity":"EPIC",
                       "sounds":"0\tPlay\tVO_A\tRoar\n3\tStart of the game\tVO_B\nnonsense\n0\tNo file"},
                      {"id":"BE_2","name":"B","set":"BE","classes":["MAGE"],"type":"WEAPON","rarity":"EPIC",
                       "cost":4,"attack":3,"health":2}],
             "game":{"version":"37","servers":["https://one/"],"files":[{"key":"abcdef01","start":36}],
                     "headers":{"3605052372":"BXZvcmJpcw=="},"sounds":"Roar\t0 100 20\nVO_B with a space\t0 200 30 5 60 40 80"}}
            """.trimIndent()
        val index = json.decodeFromString(CardIndex.serializer(), text)
        val card = checkNotNull(index.card("BE_1"))
        assertEquals(listOf(null, null, null), Stat.entries.map { it.of(card) })
        assertEquals(listOf(4, 3, 2), Stat.entries.map { stat -> index.card("BE_2")?.let(stat.of) })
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

    @Test
    fun `an entrance is all that is heard when the card is played`() {
        fun entrance(
            rows: String,
            starts: String = "",
        ) = json.decodeFromString<Card>(
            """{"id":"A","name":"A","set":"S","classes":[],"type":"MINION","rarity":"FREE","sounds":"$rows","starts":"$starts"}""",
        ).entrance
        val rows = """0\tEntrance\tVO\tHorns\n0\tPlay\tVO\n0\tMusic\tHorns"""
        assertEquals(CardSound(0, "Entrance", listOf("VO", "Horns")), entrance(rows))
        val late = checkNotNull(entrance(rows, """VO\t0.25\t1\nHorns\t0\t0.8\nnonsense"""))
        assertEquals(mapOf("VO" to SoundStart(0.25f, 1f), "Horns" to SoundStart(0f, 0.8f)), late.starts)
        val odd = checkNotNull(entrance(rows, """VO\tsoon\t0.5\nHorns\t9999\t-1"""))
        assertEquals(mapOf("VO" to SoundStart(0f, 0.5f), "Horns" to SoundStart()), odd.starts)
        assertEquals(SoundStart(), entrance(rows, """VO\tNaN\tNaN""")?.starts?.get("VO"))
        assertEquals(CardSound(0, "Play 1", listOf("VO")), entrance("""0\tAttack\tHa\n0\tPlay 1\tVO\n0\tPlay 2\tVO2""", """VO\t1\t1"""))
        val fireball = checkNotNull(entrance("""0\tCast\twhoosh\tbang\n1\tJaina\tVO""", """bang\t1.4\t0.7\nwhoosh\t0\t1\t1.5"""))
        assertEquals("Cast", fireball.label)
        assertEquals(mapOf("bang" to SoundStart(1.4f, 0.7f), "whoosh" to SoundStart(lasts = 1.5f)), fireball.starts)
        assertEquals("Music", entrance("""0\tMusic\tHorns\n2\tPlay\tEmote""")?.label)
        assertNull(entrance("""0\tPlay against Uther\tVO\n0\tDeath\tAah"""))
    }
}
