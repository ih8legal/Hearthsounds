package io.github.ih8legal.hearthsounds.art

import android.graphics.Bitmap
import android.graphics.Color
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.Loads
import io.github.ih8legal.hearthsounds.data.PartStore
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import java.io.IOException
import java.nio.ByteBuffer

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

/** Everything it takes to draw a golden or signature version of a card's art. */
class LoadedLook(
    val look: Look,
    val textures: Map<Int, LoadedTexture>,
    /** The picture inside the bars around it, in pixels of the look's main texture and from the top. */
    val inside: ArtTrim.Bounds,
) {
    private var shownAt = 0L

    /** How long this has been moving. The full screen goes on where the card's page was. */
    fun seconds(now: Long): Double {
        if (shownAt == 0L) shownAt = now
        return (now - shownAt) / 1e9
    }
}

/** The lowest row of its [pixels] comes first. */
class LoadedTexture(
    val pixels: Bitmap,
    val source: TextureSource,
)

/** Loads golden and signature art: the list that says how to draw a set's cards, and then the textures. */
class ArtStore(
    private val lists: DrawingLists<ArtList>,
    private val parts: PartStore,
    scope: CoroutineScope,
) {
    /** Their pictures take a few megabytes of memory each. */
    private val looks = Loads<String, LoadedLook>(scope, most = 6)

    suspend fun load(
        card: Card,
        version: ArtVersion,
        index: CardIndex,
    ): Result<LoadedLook> {
        val mark = index.set(card.set)?.art.orEmpty()
        val result =
            runCatching {
                looks.get("${card.id} ${version.code} $mark") { make(card, version, lists.get(card.set, mark, index.schema).content) }
            }
        currentCoroutineContext().ensureActive()
        return result
    }

    private suspend fun make(
        card: Card,
        version: ArtVersion,
        list: ArtList,
    ): LoadedLook {
        val look = list.look(card.id, version.code) ?: throw IOException("The list doesn't say how to draw ${card.id} ${version.code}")
        val loaded =
            coroutineScope {
                look.textures.map { async { it to texture(list.texture(it), list.servers) } }.awaitAll().toMap()
            }
        parts.makeRoom()
        val main = loaded.getValue(look.main).pixels
        // What moves at the edge of the picture can bend the bar into it, so stay further away from that.
        val inside =
            ArtTrim.bounds(main.width, main.height, inside = 3) { x, y ->
                main.getPixel(x, main.height - 1 - y) or Color.BLACK // Its alpha means something else.
            }
        return LoadedLook(look, loaded, inside)
    }

    private suspend fun texture(
        source: TextureSource,
        from: List<String>,
    ): LoadedTexture =
        parts.load(source.place, from) { bytes ->
            val bitmap = Bitmap.createBitmap(source.width, source.height, Bitmap.Config.ARGB_8888)
            bitmap.isPremultiplied = false // The alpha is a number like the others, and mustn't change them.
            bitmap.copyPixelsFromBuffer(ByteBuffer.wrap(source.pixels(bytes)))
            LoadedTexture(bitmap, source)
        }
}
