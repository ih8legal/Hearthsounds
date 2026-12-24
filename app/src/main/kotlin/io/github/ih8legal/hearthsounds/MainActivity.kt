package io.github.ih8legal.hearthsounds

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import io.github.ih8legal.hearthsounds.ui.AppRoot
import io.github.ih8legal.hearthsounds.ui.AppTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        // The status bar always sits on the dark red header or on art.
        enableEdgeToEdge(statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT))
        // AppRoot draws its own shade behind the navigation buttons, in the app's colors.
        window.isNavigationBarContrastEnforced = false
        super.onCreate(savedInstanceState)
        setContent { AppTheme { AppRoot() } }
    }

    override fun onStop() {
        super.onStop()
        if (!isChangingConfigurations) (application as App).player.stop()
    }
}
