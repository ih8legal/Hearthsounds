package io.github.ih8legal.hearthsounds.share

/** Names for shared files, such as "G'huun - Play.m4a". */
object FileNames {
    private const val LONGEST = 80
    private val notAllowed = Regex("""[\\/:*?"<>|\p{Cntrl}]+""")

    fun of(
        cardName: String,
        label: String,
        extension: String,
    ): String {
        val name = "$cardName - $label".replace(notAllowed, " ").replace(Regex(" +"), " ")
        return name.take(LONGEST).trim(' ', '.') + "." + extension
    }
}
