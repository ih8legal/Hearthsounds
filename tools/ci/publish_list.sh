#!/usr/bin/env bash
# Publishes the card list where the app looks for a newer one: the card-list branch. Each new list
# replaces the branch's only commit, so the repo stays small. Does nothing if the list is the same
# as the published one except for the time it was made.
#
#   bash tools/ci/publish_list.sh app/src/main/assets/index.json
set -euo pipefail
list=$1
branch=card-list
content() { jq -cS 'del(.built)'; }

if ! jq -e '.game.sounds | length > 0' "$list" > /dev/null; then
  echo "Not published: this list doesn't say where the game keeps its sounds"
  exit 1
fi
published=$(git ls-remote --heads origin "$branch")
if [ -n "$published" ]; then
  git fetch -q --depth 1 origin "$branch"
  if cmp -s <(content < "$list") <(git show FETCH_HEAD:index.json.gz | gunzip | content); then
    echo "Nothing new since the list of $(git log -1 --format=%ci FETCH_HEAD)"
    exit 0
  fi
fi

readme=$(git hash-object -w --stdin << 'END'
The Hearthsounds app downloads `index.json.gz` from here. The "Card list" job on the main branch
makes it and replaces this branch each time, so don't change anything here by hand.
END
)
zipped=$(gzip -9 -n -c "$list" | git hash-object -w --stdin)
tree=$(printf '100644 blob %s\tREADME.md\n100644 blob %s\tindex.json.gz\n' "$readme" "$zipped" | git mktree)
name='github-actions[bot]'
email='41898282+github-actions[bot]@users.noreply.github.com'
commit=$(git -c user.name="$name" -c user.email="$email" commit-tree "$tree" \
  -m "Card list for Hearthstone $(jq -r .game.version "$list")")
git push -q --force origin "$commit:refs/heads/$branch"
echo "Published $(jq -r .built "$list"), $(git cat-file -s "$zipped") bytes"
