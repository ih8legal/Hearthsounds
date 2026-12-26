#!/usr/bin/env bash
# Builds the website, opens it in a browser, and prints screenshots into the log, like emulator.sh does for the app.
set -euo pipefail
node --test relay/relay.test.mjs
./gradlew --no-daemon :web:wasmJsBrowserDistribution
site=web/build/dist/wasmJs/productionExecutable
# The website has a card list inside it, like the app. Newer ones come from the card-list branch.
if [ -f app/src/main/assets/index.json ]; then
  mkdir -p "$site/lists"
  cp -r app/src/main/assets/index.json app/src/main/assets/art "$site/lists/"
fi
du -ch "$site"/*.wasm "$site"/*.js | tail -n 20

browser=$(mktemp -d)
npm install --silent --no-audit --no-fund --prefix "$browser" playwright@1.66.1
npx --prefix "$browser" playwright install --with-deps chromium > /dev/null
node relay/serve.mjs "$site" 8080 &
trap 'kill %1' EXIT
sleep 2
# The relay has to get through to the real servers.
if [ -f app/src/main/assets/index.json ]; then
  key=$(jq -r '.game.files[0].key' app/src/main/assets/index.json)
  curl -fsS -H 'Sec-Fetch-Site: same-origin' -o /dev/null -w 'Relay, game file: %{http_code}, %{size_download} bytes\n' "http://localhost:8080/game/${key:0:2}/${key:2:2}/$key/0-99"
fi
curl -fsS -H 'Sec-Fetch-Site: same-origin' -o /dev/null -w 'Relay, art: %{http_code}, %{content_type}, %{size_download} bytes\n' http://localhost:8080/art/512x/EX1_298.webp
PLAYWRIGHT="$browser" node tools/ci/web_shots.mjs http://localhost:8080/
