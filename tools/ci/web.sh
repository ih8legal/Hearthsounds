#!/usr/bin/env bash
# Builds the website, opens it in a browser, and prints screenshots into the log, like emulator.sh does for the app.
set -euo pipefail
node --test relay/relay.test.mjs
./gradlew --no-daemon :web:wasmJsBrowserDistribution
site=web/build/dist/wasmJs/productionExecutable
du -ch "$site"/*.wasm "$site"/*.js | tail -n 20

browser=$(mktemp -d)
npm install --silent --no-audit --no-fund --prefix "$browser" playwright@1.66.1
npx --prefix "$browser" playwright install --with-deps chromium > /dev/null
node relay/serve.mjs "$site" 8080 &
trap 'kill %1' EXIT
PLAYWRIGHT="$browser" node tools/ci/web_shots.mjs http://localhost:8080/
