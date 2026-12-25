#!/usr/bin/env bash
# Scratch: larger screenshots of the new screens, and a film.
set -u
only() { echo "-Pandroid.testInstrumentationRunnerArguments.class=$1"; }
P=io.github.ih8legal.hearthsounds
./gradlew --no-daemon :app:connectedDebugAndroidTest "$(only $P.DetailsTest,$P.FirstStartTest)"
rm -rf shots; adb pull /sdcard/Download/shots shots
adb shell wm size 540x1200; adb shell wm density 210
./gradlew --no-daemon :app:connectedDebugAndroidTest "$(only $P.FilmTest)"
adb pull /sdcard/Download/shots/film.mp4 shots/film.mp4
for png in shots/*.png; do
  convert "$png" -resize 800x -quality 82 shots/small.jpg
  echo "SHOT-BEGIN $(basename "$png" .png)"
  base64 -w 2000 shots/small.jpg
  echo "SHOT-END"
done
rm -f shots/small.jpg
ls -l shots
echo "FILM-BEGIN"
base64 -w 4000 shots/film.mp4
echo "FILM-END"
grep -h -A12 '<failure' -r app/build/outputs/androidTest-results --include='*.xml' -B1 | cut -c1-600
exit 0
