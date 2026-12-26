package io.github.ih8legal.hearthsounds.audio

import java.io.File

fun WavWriter.write(
    pcm: Pcm,
    file: File,
) {
    file.writeBytes(bytes(pcm))
}
