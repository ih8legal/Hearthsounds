@file:OptIn(kotlin.js.ExperimentalWasmJsInterop::class)

package io.github.ih8legal.hearthsounds.share

import io.github.ih8legal.hearthsounds.audio.BrowserLoadedSound
import io.github.ih8legal.hearthsounds.data.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.await
import kotlin.js.JsAny
import kotlin.js.Promise

private external interface BrowserShareOutcome : JsAny {
    val shared: Boolean
    val cancelled: Boolean
    val downloaded: Boolean
}
@JsFun("(size) => new Uint8Array(size)")
private external fun newShareBytes(size: Int): JsAny
@JsFun("(bytes, index, value) => { bytes[index] = value; }")
private external fun setShareByte(bytes: JsAny, index: Int, value: Int)
@JsFun("""async (name, mime, bytes) => {
    const download = () => {
        const blob = new Blob([bytes], { type: mime });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = name;
        link.style.display = 'none';
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
    };
    const file = new File([bytes], name, { type: mime });
    if (!navigator.share || !navigator.canShare || !navigator.canShare({ files: [file] })) {
        download();
        return { shared: false, cancelled: false, downloaded: true };
    }
    try {
        await navigator.share({ files: [file] });
        return { shared: true, cancelled: false, downloaded: false };
    } catch (error) {
        if (error && error.name === 'AbortError') return { shared: false, cancelled: true, downloaded: false };
        download();
        return { shared: false, cancelled: false, downloaded: true };
    }
}""")
private external fun shareFile(name: String, mime: String, bytes: JsAny): Promise<BrowserShareOutcome>
@JsFun("""(name, mime, bytes) => {
    const blob = new Blob([bytes], { type: mime });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    link.style.display = 'none';
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
}""")
private external fun downloadFile(name: String, mime: String, bytes: JsAny)

class BrowserSharing : ShareService {
    override val supportsClip: Boolean = false
    override suspend fun shareClip(request: ShareRequest): ShareResult = ShareResult.CANCELLED
    override suspend fun shareSound(request: ShareRequest): ShareResult {
        val input = wav(request.sound).toJsBytes()
        val name = fileName(request.cardName, request.soundName)
        val outcome = try {
            shareFile(name, "audio/wav", input).await()
        } catch (e: CancellationException) {
            throw e
        } catch (_: Throwable) {
            null
        }
        return when {
            outcome?.shared == true -> ShareResult.SHARED
            outcome?.cancelled == true -> ShareResult.CANCELLED
            outcome?.downloaded == true -> ShareResult.DOWNLOADED
            outcome == null -> {
                downloadFile(name, "audio/wav", input)
                ShareResult.DOWNLOADED
            }
            else -> ShareResult.DOWNLOADED
        }
    }
    override suspend fun saveSound(request: ShareRequest): ShareResult {
        downloadFile(fileName(request.cardName, request.soundName), "audio/wav", wav(request.sound).toJsBytes())
        return ShareResult.DOWNLOADED
    }
    private fun wav(sound: io.github.ih8legal.hearthsounds.audio.SoundClip): ByteArray {
        val loaded = sound as? BrowserLoadedSound ?: throw IOException("This sound isn't ready to save")
        return io.github.ih8legal.hearthsounds.audio.WavWriter.bytes(loaded.pcm)
    }
    private fun fileName(cardName: String, soundName: String) =
        "${safe(cardName)} - ${safe(soundName)}.wav"
    private fun safe(value: String) =
        value.replace(Regex("[^A-Za-z0-9 ._-]"), "_").trim().ifEmpty { "Hearthsounds" }
    private fun ByteArray.toJsBytes(): JsAny {
        val result = newShareBytes(size)
        forEachIndexed { index, byte -> setShareByte(result, index, byte.toInt() and 0xFF) }
        return result
    }
}
