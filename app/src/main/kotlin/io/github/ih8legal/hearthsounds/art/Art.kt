package io.github.ih8legal.hearthsounds.art

import android.content.Context
import android.graphics.Bitmap
import coil3.imageLoader
import coil3.request.CachePolicy
import coil3.request.ImageRequest
import coil3.request.SuccessResult
import coil3.request.allowHardware
import coil3.request.transformations
import coil3.size.Size
import coil3.toBitmap
import coil3.transform.Transformation

/** Applies [ArtTrim] to images as they load. */
private object TrimBars : Transformation() {
    override val cacheKey: String = "trim-bars-2"

    override suspend fun transform(
        input: Bitmap,
        size: Size,
    ): Bitmap {
        val b = ArtTrim.bounds(input.width, input.height, pixel = input::getPixel)
        if (b.right - b.left == input.width && b.bottom - b.top == input.height) return input
        return Bitmap.createBitmap(input, b.left, b.top, b.right - b.left, b.bottom - b.top)
    }
}

/**
 * How card art is requested everywhere. It loads at full size, which is only 512 pixels, because
 * trimming leaves less of it. That also lets a card's page reuse the picture from the library.
 */
fun artRequest(
    context: Context,
    url: String,
    thumbnail: Boolean = false,
): ImageRequest {
    val request = ImageRequest.Builder(context).data(url).transformations(TrimBars)
    if (!thumbnail) request.size(Size.ORIGINAL)
    return request.build()
}

/**
 * The art as a picture that can be drawn into another one, or null if it can't be loaded.
 *
 * @param whole if the bars around it have to stay, because it goes behind the frame of a card
 */
suspend fun loadArt(
    context: Context,
    url: String,
    whole: Boolean = false,
): Bitmap? {
    val request = artRequest(context, url).newBuilder().allowHardware(false)
    // The finished card is kept in memory, so its art doesn't have to be there too.
    if (whole) request.transformations().memoryCachePolicy(CachePolicy.DISABLED)
    return (context.imageLoader.execute(request.build()) as? SuccessResult)?.image?.toBitmap()
}
