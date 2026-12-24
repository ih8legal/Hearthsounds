package io.github.ih8legal.hearthsounds.art

import android.content.Context
import android.graphics.Bitmap
import coil3.imageLoader
import coil3.request.ImageRequest
import coil3.request.SuccessResult
import coil3.request.allowHardware
import coil3.request.transformations
import coil3.size.Size
import coil3.toBitmap

/** How card art is requested everywhere, so the trimmed picture is shared between screens. */
fun artRequest(
    context: Context,
    url: String,
): ImageRequest.Builder =
    ImageRequest
        .Builder(context)
        .data(url)
        .transformations(TrimWhiteBars())

/** The art as a picture that can be drawn into a clip, or null if it can't be loaded. */
suspend fun loadArt(
    context: Context,
    url: String,
): Bitmap? {
    val request = artRequest(context, url).size(Size.ORIGINAL).allowHardware(false).build()
    return (context.imageLoader.execute(request) as? SuccessResult)?.image?.toBitmap()
}
