package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers

actual open class IOException : Exception {
    actual constructor(message: String?) : super(message)

    actual constructor(message: String?, cause: Throwable?) : super(message, cause)
}

@JsFun("(text) => text.normalize('NFD')")
private external fun jsNormalizeNfd(text: String): String

actual fun normalizeNfd(text: String): String = jsNormalizeNfd(text)

actual val ioDispatcher: CoroutineDispatcher = Dispatchers.Default
