package io.github.ih8legal.hearthsounds.cards

import coil3.ImageLoader
import coil3.asImage
import coil3.decode.DataSource
import coil3.fetch.FetchResult
import coil3.fetch.Fetcher
import coil3.fetch.ImageFetchResult
import coil3.key.Keyer
import coil3.request.ErrorResult
import coil3.request.ImageRequest
import coil3.request.Options
import coil3.request.SuccessResult
import coil3.size.pxOrElse
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import kotlinx.coroutines.CancellationException

/**
 * Asks Coil for the picture of a whole card.
 *
 * @param large if it should be good enough for the full screen. All the places that need such a one share it.
 * @param onBoard see [face]
 */
class WholeCard(
    val card: Card,
    val index: CardIndex,
    val large: Boolean = false,
    val onBoard: Boolean = false,
) {
    /** Another picture has another key. */
    val key: String get() = "${if (onBoard) "board" else "card"} ${card.id} ${index.built}${if (large) " large" else ""}"

    override fun equals(other: Any?): Boolean = other is WholeCard && other.key == key

    override fun hashCode(): Int = key.hashCode()
}

class WholeCardKeyer : Keyer<WholeCard> {
    override fun key(
        data: WholeCard,
        options: Options,
    ): String = data.key
}

/** Has the card drawn as large as it is shown. */
class WholeCardFetcher(
    private val data: WholeCard,
    private val options: Options,
    private val loader: ImageLoader,
    private val pictures: CardPictures,
) : Fetcher {
    override suspend fun fetch(): FetchResult =
        try {
            val width = if (data.large) LARGE else options.size.width.pxOrElse { LARGE }.coerceIn(SMALLEST, LARGE)
            val picture =
                with(pictures) {
                    if (data.large) drawOnce(data.card, data.index, width, data.onBoard) else draw(data.card, data.index, width, data.onBoard)
                }
            // If it counts as made smaller, Coil asks again when it's needed larger.
            ImageFetchResult(picture.asImage(), isSampled = width < LARGE, DataSource.DISK)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            if (data.onBoard) throw e else readyMade(e)
        }

    /** The normal versions of cards also exist as finished pictures. They aren't as sharp, but better than nothing. */
    private suspend fun readyMade(problem: Exception): FetchResult {
        val request = ImageRequest.Builder(options.context).data(READY_MADE.replace("{id}", data.card.id)).size(options.size)
        return when (val result = loader.execute(request.build())) {
            is SuccessResult -> ImageFetchResult(result.image, isSampled = true, result.dataSource)
            is ErrorResult -> throw problem.also { it.addSuppressed(result.throwable) }
        }
    }

    class Factory(
        private val pictures: () -> CardPictures,
    ) : Fetcher.Factory<WholeCard> {
        override fun create(
            data: WholeCard,
            options: Options,
            imageLoader: ImageLoader,
        ): Fetcher = WholeCardFetcher(data, options, imageLoader, pictures())
    }

    companion object {
        /** The width for a card's page and the full screen, in pixels. */
        const val LARGE = 1200
        private const val SMALLEST = 100
        private const val READY_MADE = "https://art.hearthstonejson.com/v1/render/latest/enUS/512x/{id}.png"
    }
}
