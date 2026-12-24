#!/usr/bin/env bash
# Runs the on-device tests on CI's emulator, then prints the screenshots into the log as small
# base64 JPEGs, so agents that can read logs but can't download files can still look at the app.
set -u
./gradlew --no-daemon :app:connectedDebugAndroidTest "$@"
result=$?

rm -rf shots
adb pull /sdcard/Download/shots shots
[ -f shots/clip.mp4 ] && ffmpeg -loglevel error -y -ss 1 -i shots/clip.mp4 -frames:v 1 shots/clip-frame.png
for png in shots/*.png; do
  [ -f "$png" ] || continue
  convert "$png" -resize 400x -quality 62 shots/small.jpg
  echo "SHOT-BEGIN $(basename "$png" .png)"
  base64 -w 2000 shots/small.jpg
  echo "SHOT-END"
done
rm -f shots/small.jpg
[ $result -eq 0 ] || adb logcat -d -t 3000 '*:E' | grep -v -i 'gralloc\|goldfish' | tail -150
exit $result
