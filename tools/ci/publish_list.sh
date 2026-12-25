#!/usr/bin/env bash
# Publishes the card list where the app looks for a newer one: the card-list branch. Each new list
# replaces the branch's only commit, so the repo stays small. Does nothing if the list is the same
# as the published one except for the time it was made.
#
#   bash tools/ci/publish_list.sh app/src/main/assets/index.json
set -euo pipefail
list=$1
branch=card-list
# The app asks for the layout it can read. A new layout gets a new name.
name=index-$(jq .schema "$list").json.gz
content() { jq -cS 'del(.built)'; }

published=$(git ls-remote --heads origin "$branch")
if [ -n "$published" ]; then
  git fetch -q --depth 1 origin "$branch"
  if git cat-file -e "FETCH_HEAD:$name" 2> /dev/null &&
    cmp -s <(content < "$list") <(git show "FETCH_HEAD:$name" | gunzip | content); then
    echo "Nothing new since the list of $(git log -1 --format=%ci FETCH_HEAD)"
    exit 0
  fi
fi

readme=$(git hash-object -w --stdin << END
The Hearthsounds app downloads \`$name\` from here. The "Card list" job on the main branch
makes it and replaces this branch each time, so don't change anything here by hand.
END
)
zipped=$(gzip -9 -n -c "$list" | git hash-object -w --stdin)
tree=$(printf '100644 blob %s\tREADME.md\n100644 blob %s\t%s\n' "$readme" "$zipped" "$name" | git mktree)
bot='github-actions[bot]'
email='41898282+github-actions[bot]@users.noreply.github.com'
commit=$(git -c user.name="$bot" -c user.email="$email" commit-tree "$tree" \
  -m "Card list for Hearthstone $(jq -r .game.version "$list")")
git push -q --force origin "$commit:refs/heads/$branch"
echo "Published $(jq -r .built "$list"), $(git cat-file -s "$zipped") bytes"
