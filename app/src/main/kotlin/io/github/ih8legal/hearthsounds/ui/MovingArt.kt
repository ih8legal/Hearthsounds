package io.github.ih8legal.hearthsounds.ui

import android.os.Build
import androidx.annotation.RequiresApi
import androidx.annotation.StringRes
import androidx.compose.animation.core.withInfiniteAnimationFrameNanos
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.MotionDurationScale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.R
import io.github.ih8legal.hearthsounds.art.ArtVersion
import io.github.ih8legal.hearthsounds.art.LookPainter
import io.github.ih8legal.hearthsounds.art.canDrawLooks
import io.github.ih8legal.hearthsounds.data.Card
import io.github.ih8legal.hearthsounds.data.CardIndex
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.flow.collectLatest

@get:StringRes
val ArtVersion.label: Int
    get() =
        when (this) {
            ArtVersion.NORMAL -> R.string.normal
            ArtVersion.GOLDEN -> R.string.golden
            ArtVersion.SIGNATURE -> R.string.signature
        }

/** The versions of a card's art that this phone can show. */
fun Card.shownVersions(): List<ArtVersion> = if (canDrawLooks) ArtVersion.of(this) else listOf(ArtVersion.NORMAL)

/**
 * Golden or signature art.
 *
 * @property painter draws it. While another version is [loading] this is still the last one, and before that there is none.
 */
class MovingArt(
    val painter: Painter?,
    val loading: Boolean,
    val retry: () -> Unit,
)

/** Loads a version of a card's art and keeps it moving, or gives null for the normal one, which is a plain picture. */
@Composable
fun movingArt(
    card: Card,
    version: ArtVersion,
    index: CardIndex,
): MovingArt? = if (version != ArtVersion.NORMAL && canDrawLooks) loadedArt(card, version, index) else null

@RequiresApi(Build.VERSION_CODES.TIRAMISU)
@Composable
private fun loadedArt(
    card: Card,
    version: ArtVersion,
    index: CardIndex,
): MovingArt {
    val store = (LocalContext.current.applicationContext as App).art
    var painter by remember(card.id) { mutableStateOf<LookPainter?>(null) }
    var loading by remember { mutableStateOf(true) }
    var tries by remember { mutableIntStateOf(0) }
    LaunchedEffect(card.id, version, index, tries) {
        loading = true
        painter = store.load(card, version, index).mapCatching(::LookPainter).getOrNull()
        loading = false
    }
    LaunchedEffect(painter) {
        val moving = painter ?: return@LaunchedEffect
        val phone = currentCoroutineContext()[MotionDurationScale]
        // It stands still while the phone's animations are switched off.
        snapshotFlow { phone?.scaleFactor == 0f }.collectLatest { still ->
            while (!still) withInfiniteAnimationFrameNanos { moving.seconds = moving.art.seconds(it) }
        }
    }
    return MovingArt(painter, loading) { tries++ }
}

/** Goes on top of the art until the version that was asked for is there. */
@Composable
fun MovingArtStatus(
    art: MovingArt,
    modifier: Modifier,
) {
    if (art.loading) {
        Box(
            modifier.testTag("loading art").size(56.dp).background(Color.Black.copy(alpha = 0.5f), CircleShape),
            contentAlignment = Alignment.Center,
        ) {
            CircularProgressIndicator(Modifier.size(32.dp), color = Color.White)
        }
    } else if (art.painter == null) {
        Surface(art.retry, modifier, shape = CircleShape, color = extraColors.card) {
            Row(
                Modifier.heightIn(min = 48.dp).padding(start = 16.dp, end = 20.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(painterResource(R.drawable.ic_retry), null)
                Text(stringResource(R.string.couldnt_load))
            }
        }
    }
}
