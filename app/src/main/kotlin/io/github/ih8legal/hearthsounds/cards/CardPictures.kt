package io.github.ih8legal.hearthsounds.cards

import android.graphics.Bitmap
import android.graphics.RectF
import android.util.Half
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.Loads
import io.github.ih8legal.hearthsounds.data.PartStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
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

/** A golden card without its art. That moves, so it is drawn behind this. */
class GoldenFrame(
    val picture: Bitmap,
    /** White where the art goes, and clear everywhere else. It can be smaller than the picture. */
    val opening: Bitmap,
    /** The place of the whole square art, as shares of the picture's width and height. */
    val art: RectF,
)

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

    /** Only for the [thread]. */
    private var painter: CardPainter? = null

    private val lock = Mutex()
    private var lastKit: Kit? = null

    /** The full screen shows the same one as the card's page. */
    private val goldenFrames = Loads<String, GoldenFrame>(scope, most = 2)

    /** More at once would push each other's textures out. */
    private val drawing = Semaphore(MOST_AT_ONCE)

    /** @throws IOException if something for it can't be loaded */
    suspend fun draw(
        card: Card,
        index: CardIndex,
        width: Int,
    ): Bitmap =
        oneOfAFew {
            val kit = kit(index)
            val art = artOf(index.artUrl(card.id)) ?: throw IOException("The art of ${card.id} can't be loaded")
            kit.draw(card.face(kit.list.look(card.id)), golden = false, width, art)
        }

    /** @throws IOException if something for it can't be loaded */
    suspend fun goldenFrame(
        card: Card,
        index: CardIndex,
        width: Int,
    ): GoldenFrame =
        goldenFrames.get("${card.id} ${index.frames} $width") {
            oneOfAFew {
                val kit = kit(index)
                val face = card.face(kit.list.look(card.id))
                val layer = kit.list.layers(face, golden = true).first { it.first == CardLayer.ART }
                val box = CardBox.of(face.kind)
                GoldenFrame(
                    picture = kit.draw(face, golden = true, width, art = null),
                    opening = kit.shape(layer, box, width / 2),
                    art = kit.window(layer, box),
                )
            }
        }

    private suspend fun <T> oneOfAFew(draw: suspend () -> T): T =
        withContext(Dispatchers.Default) {
            drawing.withPermit {
                try {
                    draw()
                } catch (e: CancellationException) {
                    throw e
                } catch (e: IllegalStateException) {
                    startOver()
                    throw e
                }
            }
        }

    /** Android can take everything away that was on the graphics chip. The next card starts with nothing then. */
    private suspend fun startOver() {
        lock.withLock { lastKit = null }
        withContext(thread) { painter = null }
    }

    private suspend fun kit(index: CardIndex): Kit =
        lock.withLock {
            lastKit?.takeIf { it.mark == index.frames } ?: newKit(index).also {
                lastKit?.close()
                lastKit = it
            }
        }

    private suspend fun newKit(index: CardIndex): Kit {
        val list = lists.get(FRAMES, index.frames, index.schema)
        return Kit(index.frames, list, withContext(thread) { painter ?: CardPainter().also { painter = it } })
    }

    /** Everything that was loaded for one list. */
    private inner class Kit(
        val mark: String,
        val list: FrameList,
        private val ownPainter: CardPainter,
    ) {
        private val pieces = Loads<Int, ByteArray>(scope, most = 16_000_000, size = { it.size.toLong() })
        private val letters = Loads<Int, LetterPainter>(scope, most = 8)
        private val meshes = Loads<Int, GlMesh>(scope, most = Long.MAX_VALUE)
        private val textures =
            Loads<Int, GlTexture>(scope, most = MOST_TEXTURES, size = { it.bytes }) { texture ->
                scope.launch(thread) { if (ownPainter === painter) ownPainter.delete(texture) }
            }

        suspend fun close() = textures.clear()

        private suspend fun <T> paint(work: CardPainter.() -> T): T =
            withContext(thread) {
                // Another painter doesn't know the meshes and textures of this one.
                if (ownPainter !== painter) throw IOException("What was on the graphics chip is gone")
                ownPainter.work()
            }

        private suspend fun piece(number: Int): ByteArray =
            pieces.get(number) { parts.load(list.piece(number), list.servers) { it } }

        private suspend fun letters(number: Int): LetterPainter =
            letters.get(number) { list.font(number).let { LetterPainter(it, piece(it.piece)) } }

        private suspend fun mesh(number: Int): GlMesh {
            if (number == CardLayer.SQUARE) return ownPainter.square
            return meshes.get(number) {
                val mesh = list.mesh(number)
                val points = directBuffer(piece(mesh.pointsPiece), mesh.pointsStart, mesh.pointCount * mesh.pointSize)
                val corners = directBuffer(piece(mesh.cornersPiece), mesh.cornersStart, mesh.cornerCount * mesh.cornerSize)
                paint { mesh(mesh, points, corners) }
            }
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
            golden: Boolean,
            width: Int,
            art: Bitmap?,
        ): Bitmap {
            val layers = list.layers(face, golden)
            val texts = list.frame(face.kind, golden).texts.mapNotNull { (name, room) -> face.texts[name]?.let { room to it } }
            val meshes = loadAll((layers.map { it.mesh } + texts.map { (room) -> room.mesh ?: CardLayer.SQUARE }).distinct(), ::mesh)
            val box = CardBox.of(face.kind)
            val density = width / box.width * SHARPER
            val written = coroutineScope { texts.map { async { it.first to write(it.second, it.first, density) } }.awaitAll() }
            while (true) {
                val textures = loadAll(layers.flatMap { it.textures }.distinct(), ::texture)
                paint {
                    val pictures = mutableListOf<GlTexture>()
                    try {
                        val ownArt = art?.let(::texture)?.also { pictures += it }
                        val painted = layers.map { it.on(meshes.getValue(it.mesh), textures, ownArt) }
                        val writing =
                            written.map { (room, picture) ->
                                val texture = texture(picture).also { pictures += it }
                                GlLayer(meshes.getValue(room.mesh ?: CardLayer.SQUARE), 0, room.place(), Brush.TEXT, texture)
                            }
                        paint(painted + writing, box, width)
                    } finally {
                        pictures.forEach(::delete)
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
            textures: Map<Int, GlTexture>,
            art: GlTexture?,
        ): GlLayer =
            GlLayer(
                mesh = mesh,
                piece = piece,
                at = at,
                brush = if (first == CardLayer.ART && art == null) Brush.HOLE else Brush.entries[paint.ordinal],
                first = if (first == CardLayer.ART) art else textures[first],
                firstPart = firstPart,
                second = textures[second],
                secondPart = secondPart,
                right = right?.let(textures::get),
                color = color,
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

        /** Where the corners of the art would be. It lies flat and isn't turned, so the outermost points are enough. */
        suspend fun window(
            layer: CardLayer,
            box: CardBox,
        ): RectF {
            val mesh = list.mesh(layer.mesh)
            val points = ByteBuffer.wrap(piece(mesh.pointsPiece)).order(ByteOrder.LITTLE_ENDIAN)
            val corners = ByteBuffer.wrap(piece(mesh.cornersPiece)).order(ByteOrder.LITTLE_ENDIAN)
            val (uvStart, uvSize) = checkNotNull(mesh.uv)
            val (from, count) = mesh.piece(layer.piece)
            val places =
                (from until from + count).map { corner ->
                    val at = mesh.cornersStart + corner * mesh.cornerSize
                    val number = if (mesh.cornerSize == 4) corners.getInt(at) else corners.getShort(at).toInt() and 0xffff
                    val point = mesh.pointsStart + number * mesh.pointSize

                    fun moved(row: Int) = (0..2).map { layer.at[row * 4 + it] * points.getFloat(point + it * 4) }.sum() + layer.at[row * 4 + 3]

                    fun uv(i: Int): Float {
                        val here = point + uvStart + i * uvSize
                        val number = if (uvSize == 4) points.getFloat(here) else Half.toFloat(points.getShort(here))
                        return number * layer.firstPart[i] + layer.firstPart[i + 2]
                    }
                    listOf(uv(0), moved(0), uv(1), moved(2))
                }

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
            val (left, right) = ends(0, 1)
            val (bottom, top) = ends(2, 3)
            return RectF(
                (left - box.left) / box.width,
                1 - (top - box.bottom) / box.height,
                (right - box.left) / box.width,
                1 - (bottom - box.bottom) / box.height,
            )
        }
    }

    private companion object {
        const val FRAMES = "frames"
        const val MOST_AT_ONCE = 3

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
