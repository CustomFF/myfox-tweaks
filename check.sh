#!/bin/bash
# The check a release runs, here or in CI: clones myfox-tweaks, checks out
# master (or --ref), and puts Firefox stable and beta with those tweaks and
# MyFox's themes through the map (run.py, map.py).
#
#   check.sh [--repo URL|DIR] [--ref REF] [--channel stable|beta] [--work DIR] [-- run.py args]
#
#   --repo     what to clone; by default the repository this checkout of the
#              tests branch belongs to (so its local master, before a push)
#   --ref      what to check out there: master by default, a release's commit
#   --channel  one Firefox channel; both by default
#   --work     the clone, the Firefox downloads and the themes
#              (default ~/tmp/myfox-tweaks-check; Firefox is downloaded again
#              when its copy there is half a day old)
#   after --   run.py's own: --only TEXT, --update (into this checkout's
#              covered.json), --out DIR
#
# Needs git, curl, tar, python3, gh (the themes come from a themes-* release);
# node, if there, checks the privileged JS's syntax first.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=""
REF=master
CHANNELS="stable beta"
WORK="$HOME/tmp/myfox-tweaks-check"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo) REPO=$2; shift 2 ;;
    --ref) REF=$2; shift 2 ;;
    --channel) CHANNELS=$2; shift 2 ;;
    --work) WORK=$2; shift 2 ;;
    --) shift; break ;;
    *) echo "check.sh: unknown option $1" >&2; exit 2 ;;
  esac
done
if [[ -z "$REPO" ]]; then
  REPO=$(git -C "$HERE" rev-parse --path-format=absolute --git-common-dir)
fi
# The test profiles too: /tmp may be in memory.
mkdir -p "$WORK/tmp"
export TMPDIR="$WORK/tmp"

echo "== myfox-tweaks $REF from $REPO"
rm -rf "$WORK/repo"
git clone --quiet "$REPO" "$WORK/repo"
git -C "$WORK/repo" checkout --quiet "$REF"
git -C "$WORK/repo" log -1 --format='   %h %s' | cut -c1-110

# The privileged JS parses (node won't check a .cfg: a .js copy).
if command -v node >/dev/null; then
  for f in "$WORK/repo"/autoconfig/myfox.cfg "$WORK/repo"/autoconfig/myfox/*.js; do
    cp "$f" "$WORK/syntax.js"
    node --check "$WORK/syntax.js" || { echo "check.sh: syntax error in ${f#"$WORK/repo/"}" >&2; exit 1; }
  done
fi

if [[ -z "$(find "$WORK/themes" -name '*.xpi' -mmin -720 2>/dev/null)" ]]; then
  tag=$(gh release list -R CustomFF/myfox-tweaks --limit 200 --json tagName \
        -q '[.[] | select(.tagName | startswith("themes-"))][0].tagName')
  [[ -n "$tag" && "$tag" != null ]] || { echo "check.sh: no themes-* release" >&2; exit 1; }
  rm -rf "$WORK/themes"
  gh release download "$tag" -R CustomFF/myfox-tweaks -D "$WORK/themes" -p '*.xpi'
fi

status=0
for channel in $CHANNELS; do
  ff="$WORK/firefox-$channel"
  if [[ -z "$(find "$ff/firefox/firefox" -mmin -720 2>/dev/null)" ]]; then
    product=$([[ "$channel" == beta ]] && echo firefox-beta-latest-ssl || echo firefox-latest-ssl)
    rm -rf "$ff" && mkdir -p "$ff"
    curl -fsSL --retry 3 -o "$ff.tar.xz" "https://download.mozilla.org/?product=$product&os=linux64&lang=en-US"
    tar -xf "$ff.tar.xz" -C "$ff" && rm "$ff.tar.xz"
    touch "$ff/firefox/firefox"
  fi
  echo
  echo "== $channel: $("$ff/firefox/firefox" --version)"
  python3 "$HERE/run.py" --tweaks "$WORK/repo" --firefox "$ff/firefox" --themes "$WORK/themes" "$@" || status=1
done
exit $status
