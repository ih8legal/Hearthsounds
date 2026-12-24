package io.github.ih8legal.hearthsounds.data

import android.content.res.AssetManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.decodeFromStream

private val json = Json { ignoreUnknownKeys = true }

@OptIn(ExperimentalSerializationApi::class)
class CardRepository(
    private val assets: AssetManager,
) {
    suspend fun load(): Result<CardIndex> =
        withContext(Dispatchers.Default) {
            runCatching { assets.open(INDEX_ASSET).use { json.decodeFromStream(CardIndex.serializer(), it) } }
        }

    private companion object {
        const val INDEX_ASSET = "index.json"
    }
}
