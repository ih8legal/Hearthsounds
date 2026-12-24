package io.github.ih8legal.hearthsounds.share

import android.content.Context
import android.graphics.Bitmap
import android.net.Uri
import androidx.annotation.OptIn
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.util.UnstableApi
import androidx.media3.transformer.Composition
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.EditedMediaItemSequence
import androidx.media3.transformer.ExportException
import androidx.media3.transformer.ExportResult
import androidx.media3.transformer.Transformer
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import java.io.File
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/** Turns a decoded sound into files other apps can open. */
@OptIn(UnstableApi::class)
class Exporter(
    private val context: Context,
) {
    suspend fun toM4a(
        wav: File,
        out: File,
    ) = export(out) { start(audio(wav), out.path) }

    /** A video that shows one picture for as long as the sound lasts. */
    suspend fun toClip(
        wav: File,
        durationMs: Long,
        picture: Bitmap,
        out: File,
    ) {
        val png = File.createTempFile("frame", ".png", context.cacheDir)
        try {
            withContext(Dispatchers.IO) {
                png.outputStream().use { picture.compress(Bitmap.CompressFormat.PNG, 100, it) }
            }
            val image =
                EditedMediaItem
                    .Builder(
                        MediaItem
                            .Builder()
                            .setUri(Uri.fromFile(png))
                            .setMimeType(MimeTypes.IMAGE_PNG)
                            .setImageDurationMs(durationMs.coerceAtLeast(SHORTEST_CLIP_MS))
                            .build(),
                    ).setFrameRate(FRAME_RATE)
                    .build()
            val composition =
                Composition
                    .Builder(
                        EditedMediaItemSequence.Builder(image).build(),
                        EditedMediaItemSequence.Builder(audio(wav)).build(),
                    ).build()
            export(out) { start(composition, out.path) }
        } finally {
            png.delete()
        }
    }

    private fun audio(wav: File) =
        EditedMediaItem
            .Builder(MediaItem.fromUri(Uri.fromFile(wav)))
            .setRemoveVideo(true)
            .build()

    private suspend fun export(
        out: File,
        start: Transformer.() -> Unit,
    ) = withContext(Dispatchers.Main) {
        suspendCancellableCoroutine<Unit> { waiting ->
            val transformer =
                Transformer
                    .Builder(context)
                    .setAudioMimeType(MimeTypes.AUDIO_AAC)
                    .setVideoMimeType(MimeTypes.VIDEO_H264)
                    .addListener(
                        object : Transformer.Listener {
                            override fun onCompleted(
                                composition: Composition,
                                exportResult: ExportResult,
                            ) = waiting.resume(Unit)

                            override fun onError(
                                composition: Composition,
                                exportResult: ExportResult,
                                exportException: ExportException,
                            ) {
                                out.delete()
                                waiting.resumeWithException(exportException)
                            }
                        },
                    ).build()
            waiting.invokeOnCancellation {
                context.mainExecutor.execute {
                    transformer.cancel()
                    out.delete()
                }
            }
            transformer.start()
        }
    }

    private companion object {
        const val FRAME_RATE = 30
        const val SHORTEST_CLIP_MS = 500L
    }
}
