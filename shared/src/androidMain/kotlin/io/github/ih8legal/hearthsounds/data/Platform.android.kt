package io.github.ih8legal.hearthsounds.data

import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import java.text.Normalizer

actual typealias IOException = java.io.IOException

actual fun normalizeNfd(text: String): String = Normalizer.normalize(text, Normalizer.Form.NFD)

actual val ioDispatcher: CoroutineDispatcher = Dispatchers.IO
