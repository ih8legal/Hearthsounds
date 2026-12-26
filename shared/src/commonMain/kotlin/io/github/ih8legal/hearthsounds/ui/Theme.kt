package io.github.ih8legal.hearthsounds.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/** Colors that Material 3 has no role for. */
@Immutable
data class ExtraColors(
    val bar: Color,
    val onBar: Color,
    val field: Color,
    val card: Color,
    val heading: Color,
    val gold: Color,
    val onGold: Color,
    val mana: Color,
    val onMana: Color,
    val health: Color,
    val onHealth: Color,
    /** Also for the durability of weapons and locations. */
    val armor: Color,
    val onArmor: Color,
    val wavePlayed: Color,
    val waveIdle: Color,
    val waveTrack: Color,
)

private val lightExtra =
    ExtraColors(
        bar = Color(0xFF571415),
        onBar = Color(0xFFFFE9D9),
        field = Color(0xFFFFF2DB),
        card = Color(0xFFFFF8F1),
        heading = Color(0xFF7E2A2A),
        gold = Color(0xFFFBC953),
        onGold = Color(0xFF3F2E00),
        mana = Color(0xFF3C5E98),
        onMana = Color(0xFFFFFFFF),
        health = Color(0xFFA3221C),
        onHealth = Color(0xFFFFFFFF),
        armor = Color(0xFF5B5F66),
        onArmor = Color(0xFFFFFFFF),
        wavePlayed = Color(0xFF7E2A2A),
        waveIdle = Color(0xFFA07B3A),
        waveTrack = Color(0xFFDBC491),
    )

private val darkExtra =
    ExtraColors(
        bar = Color(0xFF3D0D0D),
        onBar = Color(0xFFFFDAD7),
        field = Color(0xFF2F291D),
        card = Color(0xFF2F291D),
        heading = Color(0xFFF0C04E),
        gold = Color(0xFFF0C04E),
        onGold = Color(0xFF3F2E00),
        mana = Color(0xFF21467E),
        onMana = Color(0xFFD7E2FF),
        health = Color(0xFF8C1D18),
        onHealth = Color(0xFFFFDAD6),
        armor = Color(0xFF4A4E55),
        onArmor = Color(0xFFE2E2E9),
        wavePlayed = Color(0xFFFFB3AF),
        waveIdle = Color(0xFFA8946A),
        waveTrack = Color(0xFF5C5136),
    )

private val lightScheme =
    lightColorScheme(
        primary = Color(0xFF7E2A2A),
        onPrimary = Color(0xFFFFFFFF),
        primaryContainer = Color(0xFF571415),
        onPrimaryContainer = Color(0xFFFFE9D9),
        secondary = Color(0xFF6B5D2F),
        onSecondary = Color(0xFFFFFFFF),
        secondaryContainer = Color(0xFFFFCE5B),
        onSecondaryContainer = Color(0xFF3F2E00),
        tertiary = Color(0xFF3C5E98),
        onTertiary = Color(0xFFFFFFFF),
        background = Color(0xFFF8E6C3),
        onBackground = Color(0xFF231B05),
        surface = Color(0xFFF8E6C3),
        onSurface = Color(0xFF231B05),
        surfaceVariant = Color(0xFFEBD8AF),
        onSurfaceVariant = Color(0xFF54451D),
        surfaceTint = Color(0xFF7E2A2A),
        surfaceContainerLowest = Color(0xFFFFF8F1),
        surfaceContainerLow = Color(0xFFFFF2DB),
        surfaceContainer = Color(0xFFFFF2DB),
        surfaceContainerHigh = Color(0xFFFFF2DB),
        surfaceContainerHighest = Color(0xFFEBD8AF),
        outline = Color(0xFF887549),
        outlineVariant = Color(0xFFDBC491),
    )

private val darkScheme =
    darkColorScheme(
        primary = Color(0xFFF0C04E),
        onPrimary = Color(0xFF3F2E00),
        primaryContainer = Color(0xFF7E2A2A),
        onPrimaryContainer = Color(0xFFFFDAD7),
        secondary = Color(0xFFD9C58D),
        onSecondary = Color(0xFF3A2F05),
        secondaryContainer = Color(0xFF5C4300),
        onSecondaryContainer = Color(0xFFFFDF9B),
        tertiary = Color(0xFFADC6FF),
        onTertiary = Color(0xFF0E2F61),
        background = Color(0xFF171308),
        onBackground = Color(0xFFECE1CF),
        surface = Color(0xFF171308),
        onSurface = Color(0xFFECE1CF),
        surfaceVariant = Color(0xFF3B3426),
        onSurfaceVariant = Color(0xFFD4C5A5),
        surfaceTint = Color(0xFFF0C04E),
        surfaceContainerLowest = Color(0xFF110E05),
        surfaceContainerLow = Color(0xFF211C10),
        surfaceContainer = Color(0xFF211C10),
        surfaceContainerHigh = Color(0xFF2F291D),
        surfaceContainerHighest = Color(0xFF3B3426),
        outline = Color(0xFF9D8F72),
        outlineVariant = Color(0xFF5C5136),
    )

private val LocalExtraColors = staticCompositionLocalOf { lightExtra }

val extraColors: ExtraColors
    @Composable get() = LocalExtraColors.current

@Composable
fun AppTheme(
    dark: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    CompositionLocalProvider(LocalExtraColors provides if (dark) darkExtra else lightExtra) {
        MaterialTheme(colorScheme = if (dark) darkScheme else lightScheme, content = content)
    }
}
