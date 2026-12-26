package io.github.ih8legal.hearthsounds.art

import okhttp3.HttpUrl
import okhttp3.Interceptor
import okhttp3.Response

/**
 * The server with the art has none for a few reprints. This asks for that of the card that was printed again, which has the
 * same id without the set at its start: LEG_RLK_079 was RLK_079 before.
 */
object OriginalArt : Interceptor {
    private const val HOST = "art.hearthstonejson.com"
    private const val NOT_FOUND = 404

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val response = chain.proceed(request)
        val original = if (response.code == NOT_FOUND) of(request.url) else null
        if (original == null) return response
        response.close()
        return chain.proceed(request.newBuilder().url(original).build())
    }

    /** @return null if this can't be the art of a reprint */
    private fun of(url: HttpUrl): HttpUrl? {
        val file = url.pathSegments.last().substringAfter('_', "")
        if (url.host != HOST || '_' !in file) return null
        return url.newBuilder().setPathSegment(url.pathSize - 1, file).build()
    }
}
