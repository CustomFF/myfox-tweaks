#!/bin/bash
# build-tweaks-dist.sh [out-dir] – builds the tweaks release assets
# (default out-dir: build/dist):
#   myfox-tweaks.tar.gz  autoconfig/ and chrome/ at the archive root
#   changelog.json       CHANGELOG.md, all released versions (validated)
# The layout is a contract with MyFox: change it only together with MyFox.
set -eo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
out_dir="${1:-build/dist}"
mkdir -p "$out_dir"

# The newest version is marked if it needs no restart of Firefox after the
# one before it (needs_restart.py); older ones never are.
newest="$(python3 scripts/changelog_to_json.py --newest)"
read -r version previous <<< "$newest"
restart="yes: no version before it"
if [ -n "$previous" ]; then restart="$(python3 scripts/needs_restart.py "$previous")"; fi
echo "build-tweaks-dist: $version after $previous, restart: $restart"
mark=()
if [ "$restart" = no ]; then mark=(--no-restart); fi
python3 scripts/changelog_to_json.py "${mark[@]}" -o "$out_dir/changelog.json"

# about:myfox shows the changelog: a copy of changelog.json goes next to
# its page (autoconfig/myfox/about/), in the archive only.
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
cp -r autoconfig chrome "$stage/"
cp "$out_dir/changelog.json" "$stage/autoconfig/myfox/about/changelog.json"

# Firefox keeps the page's CSS and picture by their URL while it runs: a URL
# with the version in it is new after an update with no restart.
page="$stage/autoconfig/myfox/about/about.html"
for name in about.css cat.svg; do
  sed -i "s|\"resource://myfox/about/$name\"|\"resource://myfox/about/$name?$version\"|" "$page"
  grep -qF "/about/$name?$version\"" "$page" || {
    echo "build-tweaks-dist: about.html has no link to $name" >&2
    exit 1
  }
done

tar --exclude='__pycache__' --exclude='*.pyc' --exclude='*.swp' --exclude='*~' \
    --exclude='.DS_Store' --owner=0 --group=0 --numeric-owner \
    -czf "$out_dir/myfox-tweaks.tar.gz" -C "$stage" autoconfig chrome

echo "build-tweaks-dist: $out_dir/myfox-tweaks.tar.gz"
echo "build-tweaks-dist: $out_dir/changelog.json"
