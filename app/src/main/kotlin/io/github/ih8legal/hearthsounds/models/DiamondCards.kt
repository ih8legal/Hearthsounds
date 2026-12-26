package io.github.ih8legal.hearthsounds.models

import io.github.ih8legal.hearthsounds.cards.CardPictures
import io.github.ih8legal.hearthsounds.cards.DiamondFrame
import io.github.ih8legal.hearthsounds.cards.LoadedPixels
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.DrawingLists
import io.github.ih8legal.hearthsounds.data.Loads
import io.github.ih8legal.hearthsounds.data.PartStore
import kotlinx.coroutines.CoroutineScope
import java.io.IOException

/** Everything it takes to draw a diamond card. */
class DiamondScene(
    val model: Model,
    val frame: DiamondFrame,
    val textures: Map<Int, LoadedPixels>,
    val meshes: Map<Int, ModelPoints>,
) {
    /** The full screen goes on where the card's page was. */
    val clock = ModelClock(model.length, model.idle)
}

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
    ): DiamondScene {
        val model = list.model(card.id) ?: throw IOException("The list has no scene for ${card.id}")
        val textures = model.textures + listOfNotNull(model.backdrop)
        return parts.loadScene(list, textures, model.meshes + listOfNotNull(model.plane, model.wall)) { loads ->
            val frame =
                pictures.diamondFrame(
                    card,
                    index,
                    width,
                    backdrop = model.backdrop?.let { loads.texture(it) },
                    window = model.plane?.let { loads.mesh(it) },
                    wall = model.wall?.let { loads.mesh(it) },
                )
            DiamondScene(model, frame, model.textures.loadedWith(loads::texture), model.meshes.loadedWith(loads::points))
        }
    }

    private companion object {
        const val MODELS = "diamonds"
    }
}
