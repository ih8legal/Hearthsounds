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
  # Sheets with several pictures have to be larger to see anything on them.
  case "$png" in *-large.png) width=2400 ;; *) width=600 ;; esac
  convert "$png" -resize "${width}x>" -quality 62 shots/small.jpg
  echo "SHOT-BEGIN $(basename "$png" .png)"
  base64 -w 2000 shots/small.jpg
  echo "SHOT-END"
done
rm -f shots/small.jpg
ls shots/film | wc -l
ffmpeg -loglevel error -y -framerate 60 -i shots/film/%03d.jpg -c:v libx264 -preset slow -crf 24 -pix_fmt yuv420p -movflags +faststart shots/film.mp4
ls -l shots/film.mp4
echo "FILM-BEGIN"
base64 -w 4000 shots/film.mp4
echo "FILM-END"
[ -f shots/report.txt ] && echo "REPORT" && cat shots/report.txt
if [ $result -ne 0 ]; then
  echo "FAILED TESTS"
  grep -h -A12 '<failure' -r app/build/outputs/androidTest-results --include='*.xml' -B1 | cut -c1-400
fi
exit $result
