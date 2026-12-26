package io.github.ih8legal.hearthsounds.data

/** Display names for the codes in the card data, in the order the app shows them. */
object Names {
    val classes: Map<String, String> =
        linkedMapOf(
            "DEATHKNIGHT" to "Death Knight",
            "DEMONHUNTER" to "Demon Hunter",
            "DRUID" to "Druid",
            "HUNTER" to "Hunter",
            "MAGE" to "Mage",
            "PALADIN" to "Paladin",
            "PRIEST" to "Priest",
            "ROGUE" to "Rogue",
            "SHAMAN" to "Shaman",
            "WARLOCK" to "Warlock",
            "WARRIOR" to "Warrior",
            "NEUTRAL" to "Neutral",
        )

    val types: Map<String, String> =
        linkedMapOf(
            "MINION" to "Minion",
            "SPELL" to "Spell",
            "HERO" to "Hero",
            "WEAPON" to "Weapon",
            "LOCATION" to "Location",
        )

    val rarities: Map<String, String> =
        linkedMapOf(
            "FREE" to "Free",
            "COMMON" to "Common",
            "RARE" to "Rare",
            "EPIC" to "Epic",
            "LEGENDARY" to "Legendary",
        )

    /** Only the ones that aren't just the code in small letters. */
    val kinds: Map<String, String> = mapOf("MECHANICAL" to "Mech", "ALL" to "All types")

    /** Falls back to a readable form of the code, so a new class or type never shows as a blank. */
    fun of(
        names: Map<String, String>,
        code: String,
    ): String = names[code] ?: code.lowercase().replace('_', ' ').replaceFirstChar(Char::uppercase)
}
