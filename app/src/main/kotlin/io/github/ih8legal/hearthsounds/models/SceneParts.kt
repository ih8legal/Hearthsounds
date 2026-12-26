package io.github.ih8legal.hearthsounds.models

import io.github.ih8legal.hearthsounds.cards.LoadedMesh
import io.github.ih8legal.hearthsounds.cards.LoadedPixels
import io.github.ih8legal.hearthsounds.cards.directBuffer
import io.github.ih8legal.hearthsounds.data.PartStore
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import java.io.IOException
import java.nio.ByteBuffer

/** The points and corners of a mesh. */
class ModelPoints(
    val mesh: ModelMesh,
    val points: ByteBuffer,
    val corners: ByteBuffer,
)

/** Loads what a scene is made of, everything at the same time. */
internal class SceneParts(
    private val scope: CoroutineScope,
    private val list: ModelParts,
    private val parts: PartStore,
    textures: Set<Int>,
    meshes: Set<Int>,
) {
    private val textures =
        textures.associateWith { number ->
            scope.async {
                val source = list.texture(number)
                LoadedPixels(source, parts.load(source.place, list.servers) { directBuffer(source.pixels(it)) })
            }
        }
    private val meshes = meshes.associateWith(list::mesh)

    /** Several meshes can be in the same piece. */
    private val pieces =
        this.meshes.values
            .flatMapTo(mutableSetOf()) { listOf(it.pointsPiece, it.cornersPiece) }
            .associateWith { number -> scope.async { parts.load(list.piece(number), list.servers) { it } } }

    suspend fun texture(number: Int): LoadedPixels = textures.getValue(number).await()

    suspend fun points(number: Int): ModelPoints {
        val mesh = meshes.getValue(number)
        return ModelPoints(
            mesh = mesh,
            points = directBuffer(pieces.getValue(mesh.pointsPiece).await(), mesh.pointsStart, mesh.pointsSize),
            corners = directBuffer(pieces.getValue(mesh.cornersPiece).await(), mesh.cornersStart, mesh.cornerCount * mesh.cornerSize),
        )
    }

    /** The same mesh in the way that a card's frame has them. */
    suspend fun mesh(number: Int): LoadedMesh {
        val mesh = meshes.getValue(number)
        return LoadedMesh(mesh.asMesh(), pieces.getValue(mesh.pointsPiece).await(), pieces.getValue(mesh.cornersPiece).await())
    }
}

/**
 * Loads textures and meshes from Blizzard's servers.
 *
 * @throws IOException if one of them can't be loaded
 */
internal suspend fun <T> PartStore.loadScene(
    list: ModelParts,
    textures: Set<Int>,
    meshes: Set<Int>,
    make: suspend (SceneParts) -> T,
): T = coroutineScope { make(SceneParts(this, list, this@loadScene, textures, meshes)) }.also { makeRoom() }

internal suspend fun <T> Set<Int>.loadedWith(load: suspend (Int) -> T): Map<Int, T> =
    coroutineScope { map { async { it to load(it) } }.awaitAll().toMap() }
