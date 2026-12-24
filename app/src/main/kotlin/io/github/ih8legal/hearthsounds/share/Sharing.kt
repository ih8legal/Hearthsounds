package io.github.ih8legal.hearthsounds.share

import android.content.ClipData
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.os.Environment
import android.provider.MediaStore
import androidx.core.content.FileProvider
import io.github.ih8legal.hearthsounds.BuildConfig
import io.github.ih8legal.hearthsounds.R
import io.github.ih8legal.hearthsounds.art.loadArt
import io.github.ih8legal.hearthsounds.audio.LoadedSound
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.util.UUID

/**
 * One sound of one card, with what a shared file needs to say about it.
 *
 * @property load gives the sound again. Android may have cleared its file since [sound] was made.
 */
class SharedSound(
    val cardName: String,
    val soundName: String,
    val artUrl: String,
    val sound: LoadedSound,
    val load: suspend () -> LoadedSound,
)

class Sharing(
    private val context: Context,
) {
    private val exporter = Exporter(context)
    private val folder = File(context.cacheDir, "share")

    suspend fun clip(shared: SharedSound): File {
        val sound = shared.load()
        val out = newFile(shared, "mp4")
        val art = loadArt(context, shared.artUrl)
        val picture =
            withContext(Dispatchers.Default) {
                ClipPicture.draw(art, shared.cardName, shared.soundName, sound.peaks)
            }
        exporter.toClip(sound.wav, sound.durationMs, picture, out)
        return out
    }

    suspend fun soundFile(shared: SharedSound): File {
        val sound = shared.load()
        val out = newFile(shared, "m4a")
        exporter.toM4a(sound.wav, out)
        return out
    }

    /** Opens Android's share menu with the file. */
    fun send(
        from: Context,
        file: File,
    ) {
        val uri = FileProvider.getUriForFile(context, "${BuildConfig.APPLICATION_ID}.files", file)
        val send = Intent(Intent.ACTION_SEND)
        send.type = typeOf(file)
        send.putExtra(Intent.EXTRA_STREAM, uri)
        send.clipData = ClipData.newUri(context.contentResolver, file.name, uri)
        send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        from.startActivity(Intent.createChooser(send, null))
    }

    /** Puts a copy in the phone's music folder and returns the name of its subfolder. */
    suspend fun save(file: File): String =
        withContext(Dispatchers.IO) {
            val resolver = context.contentResolver
            val album = context.getString(R.string.app_name)
            val values = ContentValues()
            values.put(MediaStore.MediaColumns.DISPLAY_NAME, file.name)
            values.put(MediaStore.MediaColumns.MIME_TYPE, typeOf(file))
            values.put(MediaStore.MediaColumns.RELATIVE_PATH, "${Environment.DIRECTORY_MUSIC}/$album")
            values.put(MediaStore.MediaColumns.IS_PENDING, 1)
            val music = MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
            val uri = resolver.insert(music, values) ?: throw IOException("Couldn't make a file in Music")
            try {
                val out = resolver.openOutputStream(uri) ?: throw IOException("Couldn't write to Music")
                out.use { to -> file.inputStream().use { it.copyTo(to) } }
                values.clear()
                values.put(MediaStore.MediaColumns.IS_PENDING, 0)
                resolver.update(uri, values, null, null)
            } catch (e: Exception) {
                // Whatever went wrong, don't leave a hidden, unfinished file behind.
                resolver.delete(uri, null, null)
                throw e
            }
            album
        }

    private suspend fun newFile(
        shared: SharedSound,
        extension: String,
    ): File =
        withContext(Dispatchers.IO) {
            // Old files stay a while, because the app they were sent to may still be reading them.
            // For the same reason every file gets a folder of its own, so none is ever replaced.
            val old = System.currentTimeMillis() - KEEP_MS
            folder.listFiles()?.filter { it.lastModified() < old }?.forEach(File::deleteRecursively)
            val own = File(folder, UUID.randomUUID().toString())
            if (!own.mkdirs()) throw IOException("Couldn't make a folder to share from")
            File(own, FileNames.of(shared.cardName, shared.soundName, extension))
        }

    private fun typeOf(file: File) = if (file.extension == "mp4") "video/mp4" else "audio/mp4"

    private companion object {
        const val KEEP_MS = 60 * 60 * 1000L
    }
}
