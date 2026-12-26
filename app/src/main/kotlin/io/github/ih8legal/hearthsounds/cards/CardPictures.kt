package io.github.ih8legal.hearthsounds.cards

import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.RectF
import android.util.Half
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.art.TextureSource
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingList
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.Loads
import io.github.ih8legal.hearthsounds.data.PartStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.Executors
import kotlin.time.Duration.Companion.minutes
import kotlin.time.TimeSource

/** A golden card without its art. That moves, so it is drawn behind this. */
class GoldenFrame(
    val picture: Bitmap,
    /** White where the art goes, and clear everywhere else. It can be smaller than the picture. */
    val opening: Bitmap,
    /** The place of the whole square art, as shares of the picture's width and height. */
    val art: RectF,
)

/** A diamond card without its scene, which goes between two pictures. */
class DiamondFrame(
    val behind: Bitmap,
    /** Clear where the scene can be seen. */
    val front: Bitmap,
    /**
     * The triangles that the scene's picture is painted on. For each corner, its place on the card and then on the
     * picture. Both go from 0 to 1, to the right and up.
     */
    val window: FloatArray,
)

/** A texture's pixels, the lowest row first. */
class LoadedPixels(
    val source: TextureSource,
    val pixels: ByteBuffer,
)

/** A mesh with the bytes of its points and corners, just like they are in the game's files. */
class LoadedMesh(
    val mesh: Mesh,
    val points: ByteArray,
    val corners: ByteArray,
) {
    /** For each corner of a piece's triangles, the three numbers of its place and the two of its place on the first texture. */
    fun corners(piece: Int): List<FloatArray> {
        val points = ByteBuffer.wrap(points).order(ByteOrder.LITTLE_ENDIAN)
        val corners = ByteBuffer.wrap(corners).order(ByteOrder.LITTLE_ENDIAN)
        val (uvStart, uvSize) = checkNotNull(mesh.uv)
        val (from, count) = mesh.piece(piece)
        return (from until from + count).map { corner ->
            val at = mesh.cornersStart + corner * mesh.cornerSize
            val number = if (mesh.cornerSize == 4) corners.getInt(at) else corners.getShort(at).toInt() and 0xffff
            val point = mesh.pointsStart + number * mesh.pointSize
            FloatArray(5) { i ->
                val here = if (i < 3) point + i * 4 else point + uvStart + (i - 3) * uvSize
                if (i < 3 || uvSize == 4) points.getFloat(here) else Half.toFloat(points.getShort(here))
            }
        }
    }
}

/**
 * Draws whole cards like the game does. The frames, letters and icons come out of the game's files, and stay on the
 * phone.
 *
 * @param artOf loads the art at an address, or gives null if that isn't possible
 */
class CardPictures(
    private val lists: DrawingLists<FrameList>,
    private val parts: PartStore,
    private val artOf: suspend (String) -> Bitmap?,
    private val scope: CoroutineScope,
) {
    /** Everything that has to do with OpenGL happens here. */
    private val thread = Executors.newSingleThreadExecutor { Thread(it, "cards") }.asCoroutineDispatcher()

    private val lock = Mutex()

    /** What the next card is drawn with. Only with the [lock], like everything that has to do with who uses it. */
    private var kit: Kit? = null

    /** The full screen shows the same one as the card's page. */
    private val goldenFrames = Loads<String, GoldenFrame>(scope, most = 2)

    private val dusts = Loads<String, Bitmap>(scope, most = 1)

    /** What is being drawn for more than one place. It isn't kept here, because Coil does that. */
    private val shared = Loads<String, Bitmap>(scope, most = 0)

    /** More at once would push each other's textures out. */
    private val drawing = Semaphore(MOST_AT_ONCE)

    /** @throws IOException if something for it can't be loaded */
    suspend fun draw(
        card: Card,
        index: CardIndex,
        width: Int,
    ): Bitmap =
        withKit(index) { kit ->
            val art = artOf(index.artUrl(card.id)) ?: throw IOException("The art of ${card.id} can't be loaded")
            kit.draw(card.face(kit.list.look(card.id)), ArtVersion.NORMAL, width, art)
        }

    /** The same, but only once if two places want it at the same time. A card on its way to its page is there as well. */
    suspend fun drawOnce(
        card: Card,
        index: CardIndex,
        width: Int,
    ): Bitmap = shared.get("${card.id} ${index.built} $width") { draw(card, index, width) }

    /** @throws IOException if something for it can't be loaded */
    suspend fun goldenFrame(
        card: Card,
        index: CardIndex,
        width: Int,
    ): GoldenFrame =
        goldenFrames.get("${card.id} ${index.built} $width") {
            withKit(index) { kit ->
                val face = card.face(kit.list.look(card.id))
                val layer = kit.list.layers(face, ArtVersion.GOLDEN).first { it.first == CardLayer.ART }
                val box = CardBox.of(face.kind)
                GoldenFrame(
                    picture = kit.draw(face, ArtVersion.GOLDEN, width, art = null),
                    opening = kit.shape(layer, box, width / 2),
                    art = kit.window(layer, box),
                )
            }
        }

    /**
     * @param backdrop what is behind the scene, if that can be seen
     * @param window the mesh that the scene's picture is painted on, if it isn't the one of the frame
     * @param wall the same for what is behind the scene
     * @throws IOException if something for it can't be loaded
     */
    suspend fun diamondFrame(
        card: Card,
        index: CardIndex,
        width: Int,
        backdrop: LoadedPixels?,
        window: LoadedMesh?,
        wall: LoadedMesh?,
    ): DiamondFrame = withKit(index) { kit -> kit.diamondFrame(card.face(kit.list.look(card.id)), width, backdrop, window, wall) }

    /**
     * Clouds of dust for when a card lands. There are four, two by two.
     *
     * @throws IOException if they can't be loaded
     */
    suspend fun dust(index: CardIndex): Bitmap =
        dusts.get(index.frames) {
            val list = lists.get(FRAMES, index.frames, index.schema).content
            val source = list.texture(list.dust ?: throw IOException("The list has no dust"))
            parts.load(source.place, list.servers) { bytes ->
                val rgba = source.pixels(bytes)

                fun part(at: Int) = rgba[at].toInt() and 0xff
                val colors =
                    IntArray(source.width * source.height) { i ->
                        fun color(k: Int) = (part(i * 4 + k) * DUST[k]).toInt()
                        Color.argb(part(i * 4 + 3), color(0), color(1), color(2))
                    }
                Bitmap.createBitmap(colors, source.width, source.height, Bitmap.Config.ARGB_8888)
            }
        }

    private suspend fun <T> withKit(
        index: CardIndex,
        draw: suspend (Kit) -> T,
    ): T =
        withContext(Dispatchers.Default) {
            drawing.withPermit {
                val used = lock.withLock { kitFor(index).also { it.users++ } }
                try {
                    draw(used)
                } catch (e: CancellationException) {
                    throw e
                } catch (e: IllegalStateException) {
                    // Android can take everything away that is on the graphics chip. The next card gets a new kit then.
                    withContext(NonCancellable) { lock.withLock { if (kit === used) kit = null } }
                    throw e
                } finally {
                    withContext(NonCancellable) {
                        lock.withLock {
                            used.users--
                            used.closeIfUnused()
                        }
                    }
                }
            }
        }

    private suspend fun kitFor(index: CardIndex): Kit {
        val last = kit?.takeIf { it.mark == index.frames }
        if (last?.isGood == true) return last
        val list = lists.get(FRAMES, index.frames, index.schema)
        if (last != null && !list.isRight) return last.also { it.asked = TimeSource.Monotonic.markNow() }
        // It could be that nobody needs the parts for an older list any longer.
        scope.launch(Dispatchers.IO) { parts.makeRoom() }
        return withContext(NonCancellable) {
            val new = Kit(index.frames, list, withContext(thread) { newPainter() })
            val old = kit
            kit = new
            old?.closeIfUnused()
            new
        }
    }

    private fun newPainter(): CardPainter {
        val gl = GlContext()
        return runCatching { CardPainter(gl) }.onFailure { gl.close() }.getOrThrow()
    }

    /** Everything that was loaded for one list. */
    private inner class Kit(
        val mark: String,
        found: DrawingList<FrameList>,
        painter: CardPainter,
    ) {
        val list = found.content
        private val isRight = found.isRight

        /** When there was no better list. */
        var asked = TimeSource.Monotonic.markNow()

        /** Whether it's too early to ask for a better list. */
        val isGood get() = isRight || asked.elapsedNow() < NEXT_TRY

        /** How many cards are being drawn with it. */
        var users = 0

        /** Only for the [thread]. */
        private var painter: CardPainter? = painter

        private val pieces = Loads<Int, ByteArray>(scope, most = 16_000_000, size = { it.size.toLong() })
        private val letters = Loads<Int, LetterPainter>(scope, most = 8)
        private val meshes = Loads<Int, GlMesh>(scope, most = Long.MAX_VALUE)
        private val textures =
            Loads<Int, GlTexture>(scope, most = MOST_TEXTURES, size = { it.bytes }) { texture ->
                scope.launch(thread) { runCatching { ready()?.delete(texture) } } // The next card will notice if it can't.
            }

        /** Lets go of everything on the graphics chip once another kit has taken over and the last card is drawn. */
        suspend fun closeIfUnused() {
            if (users > 0 || kit === this) return
            withContext(thread) {
                painter?.close()
                painter = null
            }
        }

        private fun ready(): CardPainter? = painter?.also { it.use() }

        private suspend fun <T> paint(work: CardPainter.() -> T): T =
            withContext(thread) {
                // Something can still be loading for a card that nobody wants to see any longer.
                (ready() ?: throw IOException("This was for an older list")).work()
            }

        private suspend fun piece(number: Int): ByteArray =
            pieces.get(number) { parts.load(list.piece(number), list.servers) { it } }

        private suspend fun letters(number: Int): LetterPainter =
            letters.get(number) { list.font(number).let { LetterPainter(it, piece(it.piece)) } }

        private suspend fun loaded(number: Int): LoadedMesh =
            list.mesh(number).let { LoadedMesh(it, piece(it.pointsPiece), piece(it.cornersPiece)) }

        private suspend fun mesh(number: Int): GlMesh {
            if (number == CardLayer.SQUARE) return paint { square }
            return meshes.get(number) { loaded(number).let { paint { mesh(it) } } }
        }

        private suspend fun texture(number: Int): GlTexture =
            textures.get(number) {
                val source = list.texture(number)
                val pixels = parts.load(source.place, list.servers) { directBuffer(source.pixels(it)) }
                paint { texture(source, pixels) }
            }

        /** @param art the card's art, or null to leave a hole in its place */
        suspend fun draw(
            face: CardFace,
            version: ArtVersion,
            width: Int,
            art: Bitmap?,
        ): Bitmap = draw(list.layers(face, version), texts(face, version), CardBox.of(face.kind), width, art)

        private fun texts(
            face: CardFace,
            version: ArtVersion,
        ) = list.frame(face.kind, version).texts.mapNotNull { (name, room) -> face.texts[name]?.let { room to it } }

        suspend fun diamondFrame(
            face: CardFace,
            width: Int,
            backdrop: LoadedPixels?,
            window: LoadedMesh?,
            wall: LoadedMesh?,
        ): DiamondFrame {
            val box = CardBox.DIAMOND
            // Meshes that a scene brings along get the number of what they are for.
            val own = mapOf(CardLayer.MODEL to window, CardLayer.BACKDROP to wall)
            val (inside, frame) = list.layers(face, ArtVersion.DIAMOND).partition { it.first in own }
            val (opening, behind) =
                own.map { (what, mesh) ->
                    inside.single { it.first == what }.let { if (mesh == null) it else it.copy(mesh = what, piece = 0) }
                }
            return DiamondFrame(
                behind = draw(listOf(behind) + frame, emptyList(), box, width, backdrop = backdrop, own = own),
                // What the scene can hide isn't there once more, because the opening comes first.
                front = draw(listOf(opening) + frame, texts(face, ArtVersion.DIAMOND), box, width, own = own),
                window =
                    places(window ?: loaded(opening.mesh), opening)
                        .flatMap { (right, up, u, v) ->
                            listOf((right - box.left) / box.width, (up - box.bottom) / box.height, u, v)
                        }.toFloatArray(),
            )
        }

        /** @param own meshes that aren't in the list, by the numbers that the layers have for them */
        private suspend fun draw(
            layers: List<CardLayer>,
            texts: List<Pair<FrameText, String>>,
            box: CardBox,
            width: Int,
            art: Bitmap? = null,
            backdrop: LoadedPixels? = null,
            own: Map<Int, LoadedMesh?> = emptyMap(),
        ): Bitmap {
            val numbers = layers.map { it.mesh } + texts.map { (room) -> room.mesh ?: CardLayer.SQUARE }
            val listed = loadAll(numbers.distinct() - own.keys, ::mesh)
            val density = width / box.width * SHARPER
            val written = coroutineScope { texts.map { async { it.first to write(it.second, it.first, density) } }.awaitAll() }
            while (true) {
                val textures = loadAll(layers.flatMap { it.textures }.distinct(), ::texture)
                paint {
                    val pictures = mutableListOf<GlTexture>()
                    val ownMeshes = own.filterKeys(numbers::contains).mapValues { (_, loaded) -> mesh(checkNotNull(loaded)) }
                    val meshes = listed + ownMeshes
                    try {
                        val given =
                            mapOf(
                                CardLayer.ART to art?.let(::texture)?.also { pictures += it },
                                CardLayer.BACKDROP to backdrop?.let { texture(it.source, it.pixels.duplicate()) }?.also { pictures += it },
                            )
                        val painted = layers.map { it.on(meshes.getValue(it.mesh), textures[it.first] ?: given[it.first], textures) }
                        val writing =
                            written.map { (room, picture) ->
                                val texture = texture(picture).also { pictures += it }
                                GlLayer(meshes.getValue(room.mesh ?: CardLayer.SQUARE), 0, room.place(), Brush.TEXT, texture)
                            }
                        paint(painted + writing, box, width)
                    } finally {
                        pictures.forEach(::delete)
                        ownMeshes.values.forEach(::delete)
                    }
                }?.let { return it }
                // Another card's textures needed the room before this one was painted.
            }
        }

        private suspend fun <T> loadAll(
            numbers: List<Int>,
            load: suspend (Int) -> T,
        ): Map<Int, T> = coroutineScope { numbers.map { async { it to load(it) } }.awaitAll().toMap() }

        private fun CardLayer.on(
            mesh: GlMesh,
            texture: GlTexture?,
            textures: Map<Int, GlTexture>,
        ): GlLayer =
            GlLayer(
                mesh = mesh,
                piece = piece,
                at = at,
                brush =
                    when {
                        first == CardLayer.MODEL -> Brush.WINDOW
                        first == CardLayer.ART && texture == null -> Brush.HOLE
                        else -> Brush.entries[paint.ordinal]
                    },
                first = texture,
                firstPart = firstPart,
                second = textures[second],
                secondPart = secondPart,
                right = right?.let(textures::get),
                color = if (first == CardLayer.BACKDROP && texture == null) BLACK else color,
                secondColor = secondColor,
                split = split,
                halves = right != null || paint == PartPaint.TINT,
            )

        private suspend fun write(
            text: String,
            room: FrameText,
            density: Float,
        ): Bitmap = letters(room.font).write(text, room, density, room.margin())

        /** What can be seen of the art. */
        suspend fun shape(
            layer: CardLayer,
            box: CardBox,
            width: Int,
        ): Bitmap {
            val shape = GlLayer(mesh(layer.mesh), layer.piece, layer.at, Brush.SHAPE)
            return paint { checkNotNull(paint(listOf(shape), box, width)) }
        }

        /**
         * For each corner of a layer's triangles, where it is on the card, to the right and up, and where on the first
         * texture. The layer is seen from the front.
         */
        private fun places(
            mesh: LoadedMesh,
            layer: CardLayer,
        ): List<FloatArray> =
            mesh.corners(layer.piece).map { corner ->
                fun moved(row: Int) = (0..2).map { layer.at[row * 4 + it] * corner[it] }.sum() + layer.at[row * 4 + 3]

                fun uv(i: Int) = corner[3 + i] * layer.firstPart[i] + layer.firstPart[i + 2]
                floatArrayOf(moved(0), moved(2), uv(0), uv(1))
            }

        /** Where the corners of the art would be. It lies flat and isn't turned, so the outermost points are enough. */
        suspend fun window(
            layer: CardLayer,
            box: CardBox,
        ): RectF {
            val places = places(loaded(layer.mesh), layer)

            /** Where 0 and 1 of the texture's direction are on the card. */
            fun ends(
                texture: Int,
                card: Int,
            ): Pair<Float, Float> {
                val first = places.minBy { it[texture] }
                val last = places.maxBy { it[texture] }
                val whole = (last[card] - first[card]) / (last[texture] - first[texture])
                return (first[card] - first[texture] * whole).let { it to it + whole }
            }
            val (left, right) = ends(2, 0)
            val (bottom, top) = ends(3, 1)
            return RectF(
                (left - box.left) / box.width,
                1 - (top - box.bottom) / box.height,
                (right - box.left) / box.width,
                1 - (bottom - box.bottom) / box.height,
            )
        }
    }

    private companion object {
        /** This is what the game has behind some scenes that cover everything there. */
        val BLACK = listOf(0f, 0f, 0f, 1f)

        /** How much of its red, green and blue is left in the light on the game's board. */
        val DUST = floatArrayOf(0.8f, 0.73f, 0.65f)

        const val FRAMES = "frames"
        const val MOST_AT_ONCE = 3

        /** How long to wait until the right list is asked for again, if only an older one could be had. */
        val NEXT_TRY = 1.minutes

        /** In bytes. One card takes up to 35 MB. */
        const val MOST_TEXTURES = 120_000_000L

        /** Texts are drawn larger than they are shown, so that they stay sharp wherever they are on the card. */
        const val SHARPER = 2

        /** A text that is painted on a mesh fills it, so its picture can't have anything around it. */
        fun FrameText.margin(): Float = if (mesh == null) 0.1f else 0f

        /** The place of the picture: a flat one is as large as its room and what is around that. */
        fun FrameText.place(): List<Float> {
            if (mesh != null) return at
            val size = listOf(width + 2 * margin(), height + 2 * margin(), 1f, 1f)
            return at.mapIndexed { i, number -> number * size[i % 4] }
        }
    }
}
