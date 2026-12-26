package io.github.ih8legal.hearthsounds.ui

interface LibrarySettings {
    fun has(key: String): Boolean
    fun boolean(key: String, fallback: Boolean): Boolean
    fun string(key: String): String?
    fun putBoolean(key: String, value: Boolean)
    fun putString(key: String, value: String)
}
