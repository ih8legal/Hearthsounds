package io.github.ih8legal.hearthsounds

import android.content.ContentResolver
import android.media.MediaExtractor
import android.media.MediaFormat
import android.os.Bundle
import android.provider.MediaStore
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.audio.LoadedSound
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.share.SharedSound
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import kotlin.math.abs

/** Makes real files from a real sound and checks what is in them. */
@RunWith(AndroidJUnit4::class)
class SharingTest {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App

    private suspend fun index(): CardIndex = app.repository.load().getOrThrow()

    private suspend fun ragnaros(): SharedSound {
        val index = index()
        val card = index.cards.first { it.name == "Ragnaros the Firelord" && it.sounds.isNotEmpty() }
        val sound = card.sounds.first { it.label == "Play" }
        val load = suspend { app.sounds.load(sound, index::soundUrls).getOrThrow() }
        return SharedSound(card.name, sound.label, index.artUrl(card.id), load(), load)
    }

    private fun tracks(file: File): Map<String, MediaFormat> {
        val extractor = MediaExtractor()
        try {
            extractor.setDataSource(file.path)
            return (0 until extractor.trackCount)
                .map(extractor::getTrackFormat)
                .associateBy { checkNotNull(it.getString(MediaFormat.KEY_MIME)) }
        } finally {
            extractor.release()
        }
    }

    private fun assertLasts(
        sound: LoadedSound,
        format: MediaFormat?,
    ) {
        val ms = checkNotNull(format).getLong(MediaFormat.KEY_DURATION) / 1000
        assertTrue("$ms ms instead of ${sound.durationMs}", abs(ms - sound.durationMs) < 250)
    }

    @Test
    fun aSoundLoadsWithAWaveform() =
        runBlocking {
            val sound = ragnaros().sound
            assertTrue(sound.durationMs in 500..20_000)
            assertEquals(1f, sound.peaks.max(), 0.001f)
        }

    @Test
    fun aSoundFileHoldsTheWholeSound() =
        runBlocking {
            val shared = ragnaros()
            val file = app.sharing.soundFile(shared)
            assertEquals("Ragnaros the Firelord - Play.m4a", file.name)
            assertLasts(shared.sound, tracks(file)["audio/mp4a-latm"])
        }

    @Test
    fun sharingAgainLeavesTheFirstFileAlone() =
        runBlocking {
            val shared = ragnaros()
            val first = app.sharing.soundFile(shared)
            val size = first.length()
            val second = app.sharing.soundFile(shared)
            assertEquals(first.name, second.name)
            assertTrue(size > 0 && first.length() == size && second.length() > 0)
        }

    @Test
    fun aSoundIsLoadedAgainIfAndroidClearedItBeforeSharing() =
        runBlocking {
            val shared = ragnaros()
            assertTrue(shared.sound.wav.delete())
            assertLasts(shared.sound, tracks(app.sharing.soundFile(shared))["audio/mp4a-latm"])
        }

    @Test
    fun aClipHasThePictureAndTheSound() =
        runBlocking {
            val shared = ragnaros()
            val file = app.sharing.clip(shared)
            val tracks = tracks(file)
            assertLasts(shared.sound, tracks["audio/mp4a-latm"])
            val video = checkNotNull(tracks["video/avc"])
            assertLasts(shared.sound, video)
            assertEquals(720, video.getInteger(MediaFormat.KEY_WIDTH))
            assertEquals(720, video.getInteger(MediaFormat.KEY_HEIGHT))
            Phone.shell("mkdir -p /sdcard/Download/shots")
            val copy = File(checkNotNull(app.externalCacheDir), "clip.mp4")
            file.copyTo(copy, overwrite = true)
            Phone.shell("cp ${copy.path} /sdcard/Download/shots/clip.mp4")
        }

    @Test
    fun savingPutsTheFileInMusic() =
        runBlocking {
            val file = app.sharing.soundFile(ragnaros())
            assertEquals("Hearthsounds", app.sharing.save(file))
            val columns = arrayOf(MediaStore.MediaColumns.RELATIVE_PATH, MediaStore.MediaColumns.SIZE)
            val name = "${MediaStore.MediaColumns.DISPLAY_NAME} LIKE ?"
            val query =
                app.contentResolver.query(
                    MediaStore.Audio.Media.EXTERNAL_CONTENT_URI,
                    columns,
                    name,
                    arrayOf("Ragnaros the Firelord - Play%"),
                    null,
                )
            checkNotNull(query).use {
                assertTrue(it.moveToFirst())
                assertEquals("Music/Hearthsounds/", it.getString(0))
                assertEquals(file.length(), it.getLong(1))
            }
        }

    @Test
    fun aFailedSaveLeavesNothingBehind() =
        runBlocking {
            assertTrue(runCatching { app.sharing.save(File(app.cacheDir, "Never made.m4a")) }.isFailure)
            // Unfinished files are hidden unless a query asks for them.
            val query = Bundle()
            query.putInt(MediaStore.QUERY_ARG_MATCH_PENDING, MediaStore.MATCH_INCLUDE)
            query.putString(ContentResolver.QUERY_ARG_SQL_SELECTION, "${MediaStore.MediaColumns.DISPLAY_NAME} LIKE ?")
            query.putStringArray(ContentResolver.QUERY_ARG_SQL_SELECTION_ARGS, arrayOf("%Never made%"))
            val music = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI
            val columns = arrayOf(MediaStore.MediaColumns._ID)
            checkNotNull(app.contentResolver.query(music, columns, query, null)).use { assertEquals(0, it.count) }
        }
}
