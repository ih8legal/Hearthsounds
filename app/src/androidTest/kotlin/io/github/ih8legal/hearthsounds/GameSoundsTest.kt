package io.github.ih8legal.hearthsounds

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.ih8legal.hearthsounds.audio.LoadedSound
import io.github.ih8legal.hearthsounds.audio.SoundStore
import io.github.ih8legal.hearthsounds.data.CardIndex
import io.github.ih8legal.hearthsounds.data.CardSound
import io.github.ih8legal.hearthsounds.data.GameServers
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
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.io.IOException
import java.util.Collections
import kotlin.math.abs
import kotlin.math.roundToInt

/** Gets real sounds out of the game's files on Blizzard's servers. */
@RunWith(AndroidJUnit4::class)
class GameSoundsTest {
    private val app = InstrumentationRegistry.getInstrumentation().targetContext.applicationContext as App
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val folders = mutableListOf<File>()

    /** The servers that were asked, in order. */
    private val asked = Collections.synchronizedList(mutableListOf<String>())

    private suspend fun index(): CardIndex = app.repository.load().getOrThrow()

    private fun servers(index: CardIndex) = index.game.servers.map { it.substringAfter("//").substringBefore("/") }

    private fun sound(name: String) = CardSound(0, name, listOf(name))

    private fun newFolder() = File(app.cacheDir, "test-${System.nanoTime()}").also { folders += it }

    /** A store with nothing in it yet. [answer] can stand in for a server, or fail like one. */
    private fun store(
        folder: File = newFolder(),
        answer: (String, Response?) -> Response? = { _, response -> response },
    ): SoundStore {
        val client =
            OkHttpClient
                .Builder()
                .addInterceptor { chain ->
                    val server = chain.request().url.host
                    asked += server
                    answer(server, null) ?: checkNotNull(answer(server, chain.proceed(chain.request())))
                }.build()
        return SoundStore(folder, GameServers(client), scope)
    }

    private fun without(blocked: String) =
        store { server, response -> if (server == blocked) throw IOException("$server is blocked") else response }

    @After
    fun tidy() {
        scope.cancel()
        folders.forEach { it.deleteRecursively() }
    }

    /**
     * How long a sound is, and how loud each of its 48 slices is, from 0 to 9. A sound that is decoded wrong is noise
     * from start to end, so it doesn't look like this.
     */
    private data class Known(
        val ms: Long,
        val shape: String,
    ) {
        fun fits(other: Known) = abs(ms - other.ms) <= 60 && shape.indices.all { abs(shape[it] - other.shape[it]) <= 1 }
    }

    private fun look(sound: LoadedSound) = Known(sound.durationMs, sound.peaks.joinToString("") { (it * 9).roundToInt().toString() })

    @Test
    fun everyKindOfSoundIsDecodedRight() =
        runBlocking {
            val index = index()
            val store = store()
            val problems =
                KNOWN.mapNotNull { (name, known) ->
                    val found = store.load(sound(name), index).map(::look)
                    if (found.getOrNull()?.fits(known) == true) null else "$name: $found"
                }
            assertEquals(emptyList<String>(), problems)
        }

    @Test
    fun soundsFromAllOverTheListCanBeRead() =
        runBlocking {
            val index = index()
            val names = index.cards.flatMap { card -> card.sounds.flatMap { it.files } }.distinct()
            assertEquals(emptyList<String>(), names.filter { index.game.place(it) == null })
            assertTrue("${names.size} sounds", names.size > 25_000)
            val some = names.indices.step(names.size / 60).map(names::get)
            val store = store()
            val start = System.nanoTime()
            val results = some.map { name -> async { name to store.load(sound(name), index) } }.awaitAll()
            Phone.report("${some.size} sounds in ${(System.nanoTime() - start) / 1_000_000} ms")
            assertEquals(emptyList<String>(), results.filter { it.second.isFailure }.map { "${it.first}: ${it.second}" })
            assertTrue(results.all { it.second.getOrThrow().durationMs in 50..120_000 })
        }

    @Test
    fun aFireballFliesBeforeItHits() =
        runBlocking {
            val index = index()
            val cast = checkNotNull(index.cards.first { it.id == "CS2_029" }.entrance)
            assertEquals(1.4f, checkNotNull(cast.starts["Shared_Fire_Impact"]).seconds)
            // The fire in the hands would burn for longer than the fireball flies.
            assertTrue(checkNotNull(checkNotNull(cast.starts["Shared_Fire_Precast_1"]).lasts) < 3)
            val (whole, bang) = store().let { store -> listOf(cast, sound("Shared_Fire_Impact")).map { store.load(it, index).getOrThrow() } }
            assertEquals(1_400f + bang.durationMs, whole.durationMs.toFloat(), 60f)
        }

    @Test
    fun theNextServerIsForWhenTheFirstDoesntAnswer() =
        runBlocking {
            val index = index()
            val (first, second) = servers(index)
            store().load(sound(ONE), index).getOrThrow()
            assertEquals(listOf(first), asked)

            asked.clear()
            val blocked = without(first)
            blocked.load(sound(ONE), index).getOrThrow()
            assertEquals(listOf(first, second), asked)
            // It remembers that for a while instead of making every sound wait.
            asked.clear()
            blocked.load(sound(ANOTHER), index).getOrThrow()
            assertEquals(listOf(second), asked)
        }

    @Test
    fun aDamagedDownloadIsNeverKept() =
        runBlocking {
            val index = index()
            val servers = servers(index)
            val range = checkNotNull(index.game.place(ONE)).range
            val junk = ByteArray((range.last - range.first + 1).toInt()) { it.toByte() }
            val store =
                store { server, response ->
                    if (server == servers.first()) response?.newBuilder()?.body(junk.toResponseBody())?.build() else response
                }
            val sound = store.load(sound(ONE), index).getOrThrow()
            assertEquals(servers, asked)
            assertTrue(look(sound).fits(KNOWN.getValue(ONE)))
        }

    @Test
    fun aServerThatIgnoresTheRangeIsNotUsed() =
        runBlocking {
            val index = index()
            val servers = servers(index)
            val store =
                store { server, response ->
                    if (server == servers.first()) response?.newBuilder()?.code(200)?.build() else response
                }
            store.load(sound(ONE), index).getOrThrow()
            assertEquals(servers, asked)
        }

    @Test
    fun aSoundThatCouldntLoadCanBeTriedAgain() =
        runBlocking {
            val index = index()
            var online = false
            val store = store { _, response -> if (online) response else throw IOException("No connection") }
            assertTrue(store.load(sound(ONE), index).isFailure)
            online = true
            assertTrue(look(store.load(sound(ONE), index).getOrThrow()).fits(KNOWN.getValue(ONE)))
        }

    /** The app's first versions kept Ogg files here, which it can't read any more. */
    @Test
    fun aFileOnThePhoneThatCantBeReadIsDownloadedAgain() =
        runBlocking {
            val index = index()
            val folder = newFolder()
            store(folder).load(sound(ONE), index).getOrThrow()
            val kept = checkNotNull(File(folder, "sounds").listFiles()).single()
            store(folder).load(sound(ONE), index).getOrThrow()
            assertEquals(1, asked.size)

            kept.writeText("OggS, and then something else")
            assertTrue(look(store(folder).load(sound(ONE), index).getOrThrow()).fits(KNOWN.getValue(ONE)))
            assertEquals(2, asked.size)
        }

    private companion object {
        const val ONE = "VO_HERO_05j_Male_OrcOgre_Thanks_01"
        const val ANOTHER = "VO_HERO_01bt_Male_Goblin_ERROR_I_ATTACKED_01"

        /**
         * Real sounds for every Vorbis header the cards need, some in packed blocks, and the longest ones. When this was
         * written down, each was the same as a copy that someone else had taken out of the game.
         */
        val KNOWN =
            mapOf(
                "VO_HERO_05j_Male_OrcOgre_Thanks_01" to Known(1_920, "145678655446899967687654321210466563332122222100"),
                "VO_HERO_01bt_Male_Goblin_ERROR_I_ATTACKED_01" to Known(1_525, "358776786785269752433121059887500004778766410210"),
                "1H_EpicMace_Underlay_Attack" to Known(734, "012544699895522321111111101000000000000000000000"),
                "1H_EpicMace_Underlay_Death" to Known(1_134, "112766698776464533333211111111111111000000000000"),
                "1h_Axe_Underlay_Attack" to Known(852, "000269768749544652334232210111001000000000000000"),
                "1H_Staff_Underlay_Attack" to Known(779, "000000011121222334455697311110000000000000000000"),
                "AE_Fire_Start_02" to Known(2_644, "001354456567667788889977764444335232244332100000"),
                "TheExodar_Play" to Known(5_559, "023556787897897787878897677677554332121110000000"),
                "VO_HERO_06t_Female_Dryad_Well_Played_01" to Known(2_526, "225656587432554124431499762212258611346650111000"),
                "AV_Clickable_UR_Bones_Chimes_Click_01" to Known(1_496, "917441112212221201222221012111013012110100000000"),
                "HS_DrekThar_Stinger" to Known(6_127, "129874449665965454879866765876432111100000000000"),
                "TSC_029_GaiaTheTechtonic_Play" to Known(3_250, "036568978789876777766543322222111111100000000000"),
                "EX1_341_Attack_Lightwell" to Known(1_590, "569879875866687775755765466445533422222111100000"),
                "PrimalfinTotem_UNG_201_Play" to Known(1_498, "001123467676977787777897667654443333422222110000"),
                "tavern_crowd_laugh_reaction_1" to Known(3_969, "256899666655457433234333213212111112111101100000"),
                "HS_LegendaryStinger_Colaque" to Known(9_137, "997655446555886664643544677778877533221111100000"),
                "VO_YOG_516_Male_OldGod_Attack_01" to Known(15_830, "576674455315736774543045667554431465566659631000"),
            )
    }
}
