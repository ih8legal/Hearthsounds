package io.github.ih8legal.hearthsounds.ui

import android.content.SharedPreferences

class AndroidLibrarySettings(private val preferences: SharedPreferences) : LibrarySettings {
    override fun has(key: String): Boolean = preferences.contains(key)
    override fun boolean(key: String, fallback: Boolean): Boolean = preferences.getBoolean(key, fallback)
    override fun string(key: String): String? = preferences.getString(key, null)
    override fun putBoolean(key: String, value: Boolean) { preferences.edit().putBoolean(key, value).apply() }
    override fun putString(key: String, value: String) { preferences.edit().putString(key, value).apply() }
}
