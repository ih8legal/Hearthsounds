package io.github.ih8legal.hearthsounds.ui

import kotlin.math.abs
import kotlin.math.roundToLong

/** Formats an integer with comma thousands separators, e.g. 1234 -> "1,234". */
fun formatNumber(value: Int): String {
    val digits = abs(value).toString()
    val out = StringBuilder(digits.length + digits.length / 3 + 1)
    if (value < 0) out.append('-')
    for (i in digits.indices) {
        if (i > 0 && (digits.length - i) % 3 == 0) out.append(',')
        out.append(digits[i])
    }
    return out.toString()
}

/** Seconds with one decimal, such as "2.4". */
fun seconds(ms: Long): String {
    val tenths = (ms / 100.0).roundToLong()
    val whole = tenths / 10
    val frac = abs(tenths % 10)
    return "$whole.$frac"
}
