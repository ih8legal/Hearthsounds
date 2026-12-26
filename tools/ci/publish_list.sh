#!/usr/bin/env bash
# Publishes the card list where the app looks for a newer one: the card-list branch. With it go the files
# that say how to draw each set's golden and signature art, and whole cards, and the ones for how the best
# minions come into play. Each new list replaces the branch's only commit, so the repo stays small. Does
# nothing if everything is the same as what is published, except for the time the list was made.
#
#   bash tools/ci/publish_list.sh app/src/main/assets/index.json
set -euo pipefail
shopt -s inherit_errexit failglob # so a missing file stops this instead of being published as an empty one
list=$1
assets=$(dirname "$list")
branch=card-list
# The app asks for the layout it can read. A new layout gets a new name.
schema=$(jq .schema "$list")
name=index-$schema.json.gz
content() { jq -cS 'del(.built)'; }
stored() { gzip -9 -n -c "$1" | git hash-object -w --stdin; }

folder() {
  for file in "$assets/$1"/*.json; do
    blob=$(stored "$file")
    printf '100644 blob %s\t%s.gz\n' "$blob" "$(basename "$file")"
  done | git mktree
}
art_tree=$(folder art)
entrances_tree=$(folder entrances)

published=$(git ls-remote --heads origin "$branch")
if [ -n "$published" ]; then
  git fetch -q --depth 1 origin "$branch"
  if git cat-file -e "FETCH_HEAD:$name" 2> /dev/null &&
    [ "$(git rev-parse -q --verify "FETCH_HEAD:art-$schema")" = "$art_tree" ] &&
    [ "$(git rev-parse -q --verify "FETCH_HEAD:entrances-$schema")" = "$entrances_tree" ] &&
    cmp -s <(content < "$list") <(git show "FETCH_HEAD:$name" | gunzip | content); then
    echo "Nothing new since the list of $(git log -1 --format=%ci FETCH_HEAD)"
    exit 0
  fi
fi

readme=$(git hash-object -w --stdin << END
The Hearthsounds app downloads \`$name\` and the files in \`art-$schema\` and \`entrances-$schema\` from here.
The "Card list" job on the main branch makes them and replaces this branch each time, so don't change
anything here by hand.
END
)
zipped=$(stored "$list")
tree=$(printf '100644 blob %s\tREADME.md\n100644 blob %s\t%s\n040000 tree %s\tart-%s\n040000 tree %s\tentrances-%s\n' \
  "$readme" "$zipped" "$name" "$art_tree" "$schema" "$entrances_tree" "$schema" | git mktree)
bot='github-actions[bot]'
email='41898282+github-actions[bot]@users.noreply.github.com'
commit=$(git -c user.name="$bot" -c user.email="$email" commit-tree "$tree" \
  -m "Card list for Hearthstone $(jq -r .game.version "$list")")
git push -q --force origin "$commit:refs/heads/$branch"
echo "Published $(jq -r .built "$list"), $(git cat-file -s "$zipped") bytes, $(git ls-tree "$art_tree" | wc -l) art files" \
  "and $(git ls-tree "$entrances_tree" | wc -l) entrances"
