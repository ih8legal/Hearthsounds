#!/usr/bin/env bash
# Prepares a fresh Linux machine for an agent: Java 21 and the Android SDK, in the home folder. It needs no password and
# can run again. What it sets up is in .agents/env.sh, so begin a new shell with `source .agents/env.sh`.
set -euo pipefail
cd "$(dirname "$0")/.."
tools="${AGENT_TOOLS:-$HOME/hearthsounds-tools}"
mkdir -p "$tools"

# Everything is unpacked beside its place first, so a download that was cut off isn't mistaken for a finished one.
if [ ! -d "$tools/jdk" ]; then
  rm -rf "$tools/new" && mkdir "$tools/new"
  curl -fsSL "https://api.adoptium.net/v3/binary/latest/21/ga/linux/$(uname -m | sed 's/x86_64/x64/')/jdk/hotspot/normal/eclipse" |
    tar -xz -C "$tools/new" --strip-components=1
  mv "$tools/new" "$tools/jdk"
fi
export JAVA_HOME="$tools/jdk" ANDROID_HOME="$tools/android"
export PATH="$JAVA_HOME/bin:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"

if [ ! -d "$ANDROID_HOME/cmdline-tools/latest" ]; then
  rm -rf "$tools/new" && mkdir -p "$tools/new" "$ANDROID_HOME/cmdline-tools"
  curl -fsSL -o "$tools/new/sdk.zip" https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip
  # unzip isn't on every machine, but this comes with Java.
  (cd "$tools/new" && jar xf sdk.zip && chmod +x cmdline-tools/bin/*)
  mv "$tools/new/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest"
fi
rm -rf "$tools/new"
# Gradle gets the rest of the SDK by itself once the licenses are accepted.
(yes || true) | sdkmanager --licenses > /dev/null

cat > .agents/env.sh <<END
export JAVA_HOME="$JAVA_HOME" ANDROID_HOME="$ANDROID_HOME"
export PATH="\$JAVA_HOME/bin:\$PATH"
END
java -version 2>&1 | head -n 1
echo "Ready. Begin a new shell with: source .agents/env.sh"
