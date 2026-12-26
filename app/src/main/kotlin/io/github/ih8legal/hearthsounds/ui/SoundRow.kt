package io.github.ih8legal.hearthsounds.ui

import io.github.ih8legal.hearthsounds.resources.*
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.StringResource
import org.jetbrains.compose.resources.painterResource
import org.jetbrains.compose.resources.pluralStringResource
import org.jetbrains.compose.resources.stringResource
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.ih8legal.hearthsounds.App
import io.github.ih8legal.hearthsounds.audio.LoadedSound
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound

private sealed interface RowState {
    data object Loading : RowState

    data object Failed : RowState

    class Ready(
        val sound: LoadedSound,
    ) : RowState
}

/** One sound. It loads when the row first shows, because the waveform is drawn from the real audio. */
@Composable
fun SoundRow(
    key: String,
    sound: CardSound,
    index: CardIndex,
    small: Boolean,
    shape: Shape,
    onShare: (LoadedSound) -> Unit,
) {
    val app = LocalContext.current.applicationContext as App
    var state by remember(key) { mutableStateOf<RowState>(RowState.Loading) }
    var attempt by remember(key) { mutableIntStateOf(0) }
    // True when the person tapped play before the sound was here, and hasn't picked another since.
    val waiting by app.player.waiting.collectAsStateWithLifecycle()
    val wanted = waiting == key
    DisposableEffect(key) { onDispose { app.player.forget(key) } }
    LaunchedEffect(key, attempt) {
        state = RowState.Loading
        app.sounds.load(sound, index).fold(
            onSuccess = {
                val plays = app.player.waiting.value != key || app.player.toggle(key, it)
                state = if (plays) RowState.Ready(it) else RowState.Failed
            },
            onFailure = {
                state = RowState.Failed
                app.player.forget(key)
            },
        )
    }
    val playback by app.player.playback.collectAsStateWithLifecycle()
    val current = playback?.takeIf { it.key == key }
    val ready = (state as? RowState.Ready)?.sound
    val playing = current?.playing == true

    fun loadAndPlay() {
        app.player.want(key)
        attempt++
    }

    fun press() {
        when (val now = state) {
            is RowState.Ready -> if (!app.player.toggle(key, now.sound)) loadAndPlay()
            RowState.Loading -> app.player.want(key)
            RowState.Failed -> loadAndPlay()
        }
    }
    val playLabel = stringResource(if (playing) Res.string.pause_sound else Res.string.play_sound, sound.label)

    Surface(
        Modifier.padding(horizontal = 16.dp, vertical = 1.5.dp),
        shape = shape,
        color = extraColors.card,
    ) {
        Row(
            Modifier
                .clickable(onClickLabel = playLabel, role = Role.Button, onClick = ::press)
                .fillMaxWidth()
                .heightIn(min = if (small) 60.dp else 90.dp)
                .padding(start = if (small) 8.dp else 12.dp, end = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            PlayMark(state, wanted, playing, open = current != null, small = small)
            val wave: @Composable (Modifier) -> Unit = { Wave(ready?.peaks, current?.progress, it) }
            when {
                state is RowState.Failed ->
                    Column(Modifier.weight(1f)) {
                        SoundName(sound.label, Modifier)
                        Text(
                            stringResource(Res.string.couldnt_load),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                small -> {
                    SoundName(sound.label, Modifier.weight(1f))
                    wave(Modifier.width(104.dp).height(26.dp))
                }
                else ->
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            SoundName(sound.label, Modifier.weight(1f))
                            Text(
                                ready?.let { seconds(it.durationMs) }.orEmpty(),
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        wave(Modifier.fillMaxWidth().height(28.dp))
                    }
            }
            IconButton(onClick = { ready?.let(onShare) }, enabled = ready != null) {
                Icon(painterResource(Res.drawable.ic_share), stringResource(Res.string.share_sound, sound.label))
            }
        }
    }
}

@Composable
private fun SoundName(
    name: String,
    modifier: Modifier,
) {
    Text(name, modifier, fontSize = 17.sp, fontWeight = FontWeight.Medium, maxLines = 3, overflow = TextOverflow.Ellipsis)
}

/** The gold play mark. The whole row is the button, so this is only a picture. */
@Composable
private fun PlayMark(
    state: RowState,
    wanted: Boolean,
    playing: Boolean,
    open: Boolean,
    small: Boolean,
) {
    val size = if (small) 44.dp else 52.dp
    val corner by animateDpAsState(if (open) 14.dp else size / 2, label = "corner")
    Surface(
        Modifier.size(size),
        shape = RoundedCornerShape(corner),
        color = extraColors.gold,
        contentColor = extraColors.onGold,
    ) {
        Box(contentAlignment = Alignment.Center) {
            if (state is RowState.Loading && wanted) {
                CircularProgressIndicator(Modifier.size(24.dp), color = extraColors.onGold, strokeWidth = 3.dp)
            } else {
                val icon =
                    when {
                        state is RowState.Failed -> Res.drawable.ic_retry
                        playing -> Res.drawable.ic_pause
                        else -> Res.drawable.ic_play
                    }
                Icon(painterResource(icon), null)
            }
        }
    }
}

/** @param progress how much has played, or null if this isn't the current sound */
@Composable
private fun Wave(
    peaks: FloatArray?,
    progress: Float?,
    modifier: Modifier,
) {
    val played = extraColors.wavePlayed
    val rest = if (progress == null && peaks != null) extraColors.waveIdle else extraColors.waveTrack
    Canvas(modifier) {
        val bar = 4.dp.toPx()
        val step = 6.dp.toPx()
        val count = ((size.width + step - bar) / step).toInt()
        val radius = CornerRadius(bar / 2)
        for (i in 0 until count) {
            val peak = peaks?.let { it[i * it.size / count] } ?: 0f
            val height = (peak * size.height).coerceAtLeast(bar)
            val color = if (progress != null && i < progress * count) played else rest
            drawRoundRect(color, Offset(i * step, (size.height - height) / 2), Size(bar, height), radius)
        }
    }
}

@Composable
fun RoundButton(
    icon: DrawableResource,
    description: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(onClick, modifier.size(48.dp), shape = CircleShape, color = extraColors.card) {
        Box(contentAlignment = Alignment.Center) { Icon(painterResource(icon), description) }
    }
}
