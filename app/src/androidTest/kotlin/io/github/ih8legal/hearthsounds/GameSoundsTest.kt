package io.github.ih8legal.hearthsounds

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.audio.LoadedSound
import io.github.ih8legal.hearthsounds.audio.SoundStore
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Collections
import kotlin.math.abs
import kotlin.math.sqrt

/** Gets real sounds out of the game's files on Blizzard's server, and compares them with Firestone's copies. */
@RunWith(AndroidJUnit4::class)
class GameSoundsTest {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val folders = mutableListOf<File>()

    /** The servers that were asked, in order. */
    private val asked = Collections.synchronizedList(mutableListOf<String>())

    private suspend fun index(): CardIndex =
        app.repository.load().getOrThrow().also {
            // CI goes on without this part if it can't read the game.
            assumeTrue("This list doesn't say where the game keeps its sounds", it.game != null)
        }

    private fun sound(name: String) = CardSound(0, name, listOf(name))

    /** A store with nothing in it yet. [answer] can stand in for a server, or fail like one. */
    private fun store(answer: (String, Response?) -> Response? = { _, response -> response }): SoundStore {
        val folder = File(app.cacheDir, "test-${System.nanoTime()}").also { folders += it }
        val client =
            OkHttpClient
                .Builder()
                .addInterceptor { chain ->
                    val server = chain.request().url.host
                    asked += server
                    answer(server, null) ?: checkNotNull(answer(server, chain.proceed(chain.request())))
                }.build()
        return SoundStore(folder, client, scope)
    }

    private fun without(vararg blocked: String) =
        store { server, response -> if (blocked.any { it in server }) throw IOException("$server is blocked") else response }

    @After
    fun tidy() {
        scope.cancel()
        folders.forEach { it.deleteRecursively() }
    }

    private fun samples(sound: LoadedSound): ShortArray {
        val wav = sound.wav.readBytes()
        val data = ByteBuffer.wrap(wav, WAV_HEADER, wav.size - WAV_HEADER).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer()
        return ShortArray(data.remaining()).also { data.get(it) }
    }

    /** 1 for the same sound at any volume, about 0 for unrelated ones. */
    private fun likeness(
        a: ShortArray,
        b: ShortArray,
    ): Double {
        var ab = 0.0
        var aa = 0.0
        var bb = 0.0
        for (i in 0 until minOf(a.size, b.size)) {
            ab += a[i].toDouble() * b[i]
            aa += a[i].toDouble() * a[i]
            bb += b[i].toDouble() * b[i]
        }
        return ab / sqrt(aa * bb)
    }

    @Test
    fun everyKindOfSoundIsTheSameAsItsCopy() =
        runBlocking {
            val index = index()
            val game = without("firestone")
            val copies = without("blizzard")
            val problems = mutableListOf<String>()
            for (name in KINDS) {
                val ours = game.load(sound(name), index).getOrElse { problems += "$name: $it"; null } ?: continue
                val theirs = copies.load(sound(name), index).getOrElse { problems += "$name (copy): $it"; null } ?: continue
                val like = likeness(samples(ours), samples(theirs))
                Phone.report("$name: ${ours.durationMs} ms, copy ${theirs.durationMs} ms, likeness ${"%.4f".format(like)}")
                // Written this way round because silence gives no number at all.
                if (!(like > 0.95) || abs(ours.durationMs - theirs.durationMs) > 60) problems += "$name differs: $like"
            }
            assertEquals(emptyList<String>(), problems)
        }

    @Test
    fun soundsFromAllOverTheListCanBeRead() =
        runBlocking {
            val index = index()
            val names = index.cards.flatMap { card -> card.sounds.flatMap { it.files } }.distinct().filter { index.game?.place(it) != null }
            assertTrue("${names.size} sounds are in the game", names.size > 25_000)
            val some = names.indices.step(names.size / 60).map(names::get)
            val store = without("firestone")
            val start = System.nanoTime()
            val results = some.map { name -> async { name to store.load(sound(name), index) } }.awaitAll()
            Phone.report("${some.size} sounds from the game in ${(System.nanoTime() - start) / 1_000_000} ms")
            assertEquals(emptyList<String>(), results.filter { it.second.isFailure }.map { "${it.first}: ${it.second}" })
            assertTrue(results.all { it.second.getOrThrow().durationMs in 50..120_000 })
        }

    @Test
    fun theGameIsAskedFirstAndTheCopiesAreForWhenItDoesntAnswer() =
        runBlocking {
            val index = index()
            val servers = checkNotNull(index.game).servers.map { it.substringAfter("//").substringBefore("/") }
            store().load(sound(KINDS[0]), index).getOrThrow()
            assertEquals(servers.take(1), asked)

            asked.clear()
            val blocked = without("blizzard")
            blocked.load(sound(KINDS[0]), index).getOrThrow()
            assertEquals(servers + "static.firestoneapp.com", asked.take(servers.size + 1))
            // It remembers that for a while instead of making every sound wait.
            asked.clear()
            blocked.load(sound(KINDS[1]), index).getOrThrow()
            assertTrue(asked.none { "blizzard" in it })
        }

    @Test
    fun aDamagedDownloadIsNeverKept() =
        runBlocking {
            val index = index()
            val name = KINDS[0]
            val place = checkNotNull(index.game?.place(name))
            val size = (place.range.last - place.range.first + 1).toInt()
            val store =
                store { server, response ->
                    if (response != null && "blizzard" in server) {
                        response.newBuilder().body(ByteArray(size) { it.toByte() }.toResponseBody()).build()
                    } else {
                        response
                    }
                }
            val sound = store.load(sound(name), index).getOrThrow()
            assertTrue(asked.last().endsWith("firestoneapp.com"))
            assertTrue(likeness(samples(sound), samples(without("firestone").load(sound(name), index).getOrThrow())) > 0.95)
        }

    @Test
    fun aServerThatIgnoresTheRangeIsNotUsed() =
        runBlocking {
            val store =
                store { server, response ->
                    if (response != null && "blizzard" in server) response.newBuilder().code(200).build() else response
                }
            store.load(sound(KINDS[0]), index()).getOrThrow()
            assertTrue(asked.last().endsWith("firestoneapp.com"))
        }

    private companion object {
        const val WAV_HEADER = 44

        /** Real sounds for every Vorbis header the cards need, some in packed blocks, and the longest ones. */
        val KINDS =
            listOf(
                "VO_HERO_05j_Male_OrcOgre_Thanks_01",
                "VO_HERO_01bt_Male_Goblin_ERROR_I_ATTACKED_01",
                "1H_EpicMace_Underlay_Attack",
                "1H_EpicMace_Underlay_Death",
                "1h_Axe_Underlay_Attack",
                "1H_Staff_Underlay_Attack",
                "AE_Fire_Start_02",
                "TheExodar_Play",
                "VO_HERO_06t_Female_Dryad_Well_Played_01",
                "AV_Clickable_UR_Bones_Chimes_Click_01",
                "HS_DrekThar_Stinger",
                "TSC_029_GaiaTheTechtonic_Play",
                "EX1_341_Attack_Lightwell",
                "PrimalfinTotem_UNG_201_Play",
                "TSC_Barrel_Shake",
                "HS_LegendaryStinger_Colaque",
                "VO_YOG_516_Male_OldGod_Attack_01",
            )
    }
}
