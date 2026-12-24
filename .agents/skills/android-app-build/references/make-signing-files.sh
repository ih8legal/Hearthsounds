#!/usr/bin/env bash
# Generate the shared signing key and every file the user needs, non-interactively.
# Usage: make-signing-files.sh OUT_DIR [owner/repo ...]
# Writes (all into OUT_DIR, which must be outside any git repo):
#   shared-signing.jks     the keystore itself. Back it up; it is the identity of every app signed with it.
#   signing-secrets.txt    the four secret values, ready to paste into GitHub
#   set-secrets.sh         `gh secret set` for each repo given, run by the user on their own machine
set -euo pipefail

OUT="${1:?output directory}"; shift || true
ALIAS="${KEY_ALIAS:-shared}"
mkdir -p "$OUT"
JKS="$OUT/shared-signing.jks"
[ -e "$JKS" ] && { echo "refusing to overwrite $JKS" >&2; exit 1; }

PASS="$(openssl rand -base64 24 | tr -dc 'A-Za-z0-9' | head -c 24)"
keytool -genkeypair -keystore "$JKS" -alias "$ALIAS" \
  -keyalg RSA -keysize 4096 -validity 36500 \
  -storepass "$PASS" -keypass "$PASS" -dname "CN=Personal builds" >/dev/null 2>&1

B64="$(base64 -w0 "$JKS")"
{
  echo "KEYSTORE_PASSWORD=$PASS"
  echo "KEY_ALIAS=$ALIAS"
  echo "KEY_PASSWORD=$PASS"
  echo "KEYSTORE_BASE64=$B64"
} > "$OUT/signing-secrets.txt"

{
  echo '#!/usr/bin/env bash'
  echo '# Run next to signing-secrets.txt and shared-signing.jks. Needs `gh auth login` done once.'
  echo 'set -euo pipefail'
  echo 'cd "$(dirname "$0")"'
  echo 'get() { grep "^$1=" signing-secrets.txt | cut -d= -f2-; }'
  for repo in "$@"; do
    for name in KEYSTORE_BASE64 KEYSTORE_PASSWORD KEY_ALIAS KEY_PASSWORD; do
      echo "get $name | gh secret set $name --repo $repo"
    done
  done
} > "$OUT/set-secrets.sh"
chmod +x "$OUT/set-secrets.sh"
echo "wrote $JKS, $OUT/signing-secrets.txt, $OUT/set-secrets.sh"
