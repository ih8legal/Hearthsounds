#!/usr/bin/env bash
# Prepares a fresh Linux machine for an agent: Java 21 and the Android SDK, in the home folder. It needs no password and
# can run again. What it sets up is in .agents/env.sh, so begin a new shell with `source .agents/env.sh`.
set -euo pipefail
cd "$(dirname "$0")/.."
tools="${AGENT_TOOLS:-$HOME/hearthsounds-tools}"
mkdir -p "$tools"

if [ ! -x "$tools/jdk/bin/java" ]; then
  mkdir -p "$tools/jdk"
  curl -fsSL "https://api.adoptium.net/v3/binary/latest/21/ga/linux/$(uname -m | sed 's/x86_64/x64/')/jdk/hotspot/normal/eclipse" |
    tar -xz -C "$tools/jdk" --strip-components=1
fi
export JAVA_HOME="$tools/jdk" ANDROID_HOME="$tools/android"
export PATH="$JAVA_HOME/bin:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"

if [ ! -x "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" ]; then
  mkdir -p "$ANDROID_HOME/cmdline-tools"
  curl -fsSL -o "$tools/sdk.zip" https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip
  # unzip isn't on every machine, but this comes with Java.
  (cd "$ANDROID_HOME/cmdline-tools" && jar xf "$tools/sdk.zip" && rm -rf latest && mv cmdline-tools latest && chmod +x latest/bin/*)
  rm "$tools/sdk.zip"
fi
# Gradle gets the rest of the SDK by itself once the licenses are accepted.
(yes || true) | sdkmanager --licenses > /dev/null

cat > .agents/env.sh <<END
export JAVA_HOME="$JAVA_HOME" ANDROID_HOME="$ANDROID_HOME"
export PATH="\$JAVA_HOME/bin:\$PATH"
END
java -version 2>&1 | head -n 1
echo "Ready. Begin a new shell with: source .agents/env.sh"
