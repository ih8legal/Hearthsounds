#!/usr/bin/env bash
# One-time: make a shared signing key and store it as GitHub secrets on each repo.
# Run on your own machine. The .jks is the key to every app signed with it: keep a backup
# somewhere private, and never commit it.
set -euo pipefail

ALIAS="${KEY_ALIAS:-shared}"
JKS="${1:-shared-signing.jks}"
read -rsp "Keystore password: " PASS; echo

keytool -genkeypair -v -keystore "$JKS" -alias "$ALIAS" \
  -keyalg RSA -keysize 4096 -validity 36500 \
  -storepass "$PASS" -keypass "$PASS" -dname "CN=Personal builds"

shift || true
for repo in "$@"; do          # e.g.  ih8legal/Flexboard-Lsposed ih8legal/playstore-adblock-test-
  base64 -w0 "$JKS" | gh secret set KEYSTORE_BASE64 --repo "$repo"
  gh secret set KEYSTORE_PASSWORD --repo "$repo" --body "$PASS"
  gh secret set KEY_ALIAS         --repo "$repo" --body "$ALIAS"
  gh secret set KEY_PASSWORD      --repo "$repo" --body "$PASS"
done
