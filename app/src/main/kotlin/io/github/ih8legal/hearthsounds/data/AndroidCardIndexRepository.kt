package io.github.ih8legal.hearthsounds.data

import io.github.ih8legal.hearthsounds.platform.CardIndexRepository

class AndroidCardIndexRepository(private val repository: CardRepository) : CardIndexRepository {
    override suspend fun load(): Result<CardIndex> = repository.load()
    override suspend fun refresh(current: CardIndex): CardIndex? = repository.refresh(current)
}
