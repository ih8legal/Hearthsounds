@file:OptIn(kotlin.js.ExperimentalWasmJsInterop::class)

package io.github.ih8legal.hearthsounds.ui

@JsFun("(key) => localStorage.getItem(key) !== null")
private external fun hasSetting(key: String): Boolean
@JsFun("(key) => localStorage.getItem(key)")
private external fun readSetting(key: String): String?
@JsFun("(key, value) => localStorage.setItem(key, value)")
private external fun writeSetting(key: String, value: String)

class BrowserLibrarySettings : LibrarySettings {
    override fun has(key: String): Boolean = hasSetting(key)
    override fun boolean(key: String, fallback: Boolean): Boolean = if (has(key)) readSetting(key) == "true" else fallback
    override fun string(key: String): String? = readSetting(key)
    override fun putBoolean(key: String, value: Boolean) = writeSetting(key, value.toString())
    override fun putString(key: String, value: String) = writeSetting(key, value)
}
