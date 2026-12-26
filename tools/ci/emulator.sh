#!/usr/bin/env bash
# Runs the on-device tests on CI's emulator, then prints the screenshots into the log as small
# base64 JPEGs, so agents that can read logs but can't download files can still look at the app.
set -u
app=io.github.ih8legal.hearthsounds
adb logcat -G 4M
adb logcat -c
timeout -k 10 12m ./gradlew --no-daemon :app:connectedDebugAndroidTest "$@"
result=$?
if [ $result -eq 124 ]; then
  echo "THE TESTS HANG. The last ones that started, and what the app is doing:"
  adb logcat -d -s TestRunner:I | grep "started:\|finished:" | tail -4
  adb root > /dev/null; sleep 3; adb wait-for-device
  adb shell "kill -3 \$(pidof $app)"; sleep 5
  adb shell 'cat $(ls -t /data/anr/* | head -1)' | grep -A45 '^"main"\|^"Instr' | cut -c1-200 | head -130
fi

rm -rf shots
adb pull /sdcard/Download/shots shots
[ -f shots/clip.mp4 ] && ffmpeg -loglevel error -y -ss 1 -i shots/clip.mp4 -frames:v 1 shots/clip-frame.png
for png in shots/*.png; do
  [ -f "$png" ] || continue
  # Sheets with several pictures have to be larger to see anything on them.
  case "$png" in *-large.png) width=1200 ;; *) width=400 ;; esac
  convert "$png" -resize "${width}x>" -quality 62 shots/small.jpg
  echo "SHOT-BEGIN $(basename "$png" .png)"
  base64 -w 2000 shots/small.jpg
  echo "SHOT-END"
done
rm -f shots/small.jpg
[ -f shots/report.txt ] && echo "REPORT" && cat shots/report.txt
if [ $result -ne 0 ]; then
  echo "FAILED TESTS"
  grep -h -A12 '<failure' -r app/build/outputs/androidTest-results --include='*.xml' -B1 | cut -c1-400
fi
exit $result
