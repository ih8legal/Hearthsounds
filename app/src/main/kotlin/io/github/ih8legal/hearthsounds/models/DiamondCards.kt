package io.github.ih8legal.hearthsounds.models

import io.github.ih8legal.hearthsounds.art.TextureSource
import io.github.ih8legal.hearthsounds.cards.CardPictures
import io.github.ih8legal.hearthsounds.cards.DiamondFrame
import io.github.ih8legal.hearthsounds.cards.LoadedMesh
import io.github.ih8legal.hearthsounds.cards.directBuffer
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.Loads
import io.github.ih8legal.hearthsounds.data.PartStore
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import java.io.IOException
import java.nio.ByteBuffer

/** Everything it takes to draw a diamond card. */
class DiamondScene(
    val model: Model,
    val frame: DiamondFrame,
    val textures: Map<Int, ModelTexture>,
    val meshes: Map<Int, ModelPoints>,
) {
    /** The full screen goes on where the card's page was. */
    val clock = ModelClock(model.length, model.idle)
}

/** A texture's pixels, the lowest row first. */
class ModelTexture(
    val source: TextureSource,
    val pixels: ByteBuffer,
)

/** The points and corners of a mesh. */
class ModelPoints(
    val mesh: ModelMesh,
    val points: ByteBuffer,
    val corners: ByteBuffer,
)

/** Loads diamond cards: the list that says how to draw their scenes, the textures and meshes for one, and its frame. */
class DiamondCards(
    private val lists: DrawingLists<ModelList>,
    private val parts: PartStore,
    private val pictures: CardPictures,
    scope: CoroutineScope,
) {
    /** The full screen shows the same one as the card's page. Each takes up to 20 MB of memory. */
    private val scenes = Loads<String, DiamondScene>(scope, most = 1)

    /**
     * @param width how sharp the card's frame has to be, in pixels
     * @throws IOException if something for it can't be loaded
     */
    suspend fun load(
        card: Card,
        index: CardIndex,
        width: Int,
    ): DiamondScene {
        val list = lists.get(MODELS, index.models, index.schema)
        // What was made with an older list is only good until the right one can be loaded.
        return scenes.get("${card.id} ${index.built} $width ${list.isRight}") { make(card, index, list.content, width) }
    }

    private suspend fun make(
        card: Card,
        index: CardIndex,
        list: ModelList,
        width: Int,
    ): DiamondScene =
        coroutineScope {
            val model = list.model(card.id) ?: throw IOException("The list has no scene for ${card.id}")

            suspend fun <T> all(
                numbers: Set<Int>,
                load: suspend (Int) -> T,
            ): Map<Int, T> = numbers.map { async { it to load(it) } }.awaitAll().toMap()

            val textures =
                async {
                    all(model.textures) { number ->
                        val source = list.texture(number)
                        ModelTexture(source, parts.load(source.place, list.servers) { directBuffer(source.pixels(it)) })
                    }
                }
            val meshes = (model.meshes + listOfNotNull(model.plane, model.wall)).associateWith(list::mesh)
            val pieces =
                all(meshes.values.flatMapTo(mutableSetOf()) { listOf(it.pointsPiece, it.cornersPiece) }) { number ->
                    parts.load(list.piece(number), list.servers) { it }
                }

            fun own(number: Int?): LoadedMesh? =
                number?.let(meshes::getValue)?.let {
                    LoadedMesh(it.asMesh(), pieces.getValue(it.pointsPiece), pieces.getValue(it.cornersPiece))
                }
            val frame = pictures.diamondFrame(card, index, width, model.backdrop, window = own(model.plane), wall = own(model.wall))
            DiamondScene(
                model = model,
                frame = frame,
                textures = textures.await(),
                meshes =
                    model.meshes.associateWith { number ->
                        val mesh = meshes.getValue(number)
                        ModelPoints(
                            mesh = mesh,
                            points = directBuffer(pieces.getValue(mesh.pointsPiece), mesh.pointsStart, mesh.pointsSize),
                            corners = directBuffer(pieces.getValue(mesh.cornersPiece), mesh.cornersStart, mesh.cornerCount * mesh.cornerSize),
                        )
                    },
            ).also { parts.makeRoom() }
        }

    private companion object {
        const val MODELS = "diamonds"
    }
}
