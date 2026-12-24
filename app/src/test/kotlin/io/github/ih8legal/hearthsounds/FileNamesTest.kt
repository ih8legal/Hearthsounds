package io.github.ih8legal.hearthsounds

import io.github.ih8legal.hearthsounds.share.FileNames
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FileNamesTest {
    @Test
    fun `the name says the card and the sound`() {
        assertEquals("G'huun - Play.m4a", FileNames.of("G'huun", "Play", "m4a"))
    }

    @Test
    fun `characters files can't have are replaced`() {
        assertEquals("Elder Word Flay - Play.m4a", FileNames.of("Elder Word: Flay", "Play", "m4a"))
        assertEquals("What - Who.mp4", FileNames.of("What?", "Who?", "mp4").replace("  ", " "))
    }

    @Test
    fun `long names are cut but keep their ending`() {
        val name = FileNames.of("A".repeat(200), "Play", "m4a")
        assertTrue(name.length <= 84 && name.endsWith(".m4a"))
    }
}
