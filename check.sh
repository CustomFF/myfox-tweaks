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
# Compares with the reports of the newest release that has them (run.py's
# --compare): what our rules hit now and didn't there.
#
# On Windows in Git Bash, with 7z. Needs git, curl, tar, python3, gh (the
# themes come from a themes-* release);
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
WINDOWS=""
PYTHON=python3
export PYTHONUTF8=1
if [[ "$(uname -s)" == MINGW* || "$(uname -s)" == MSYS* ]]; then
  # Git Bash: paths the Windows programs take too.
  WINDOWS=1
  PYTHON=python
  WORK=$(cygpath -m "$WORK")
  HERE=$(cygpath -m "$HERE")
fi
export TMPDIR="$WORK/tmp"

echo "== myfox-tweaks $REF from $REPO"
rm -rf "$WORK/repo"
git clone --quiet -c core.autocrlf=false "$REPO" "$WORK/repo"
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

# The newest release's reports; without them (none, no network) no comparison.
rm -rf "$WORK/reports" && mkdir -p "$WORK/reports"
for tag in $(gh release list -R CustomFF/myfox-tweaks --limit 30 --json tagName -q '.[].tagName | select(test("^[0-9]+[.][0-9]+$"))' | head -5); do
  if gh release download "$tag" -R CustomFF/myfox-tweaks -D "$WORK/reports" -p 'report-*.json' 2>/dev/null; then
    echo "== compared with $tag"
    break
  fi
done

status=0
for channel in $CHANNELS; do
  ff="$WORK/firefox-$channel"
  if [[ -z "$(find "$ff/firefox/application.ini" -mmin -720 2>/dev/null)" ]]; then
    product=$([[ "$channel" == beta ]] && echo firefox-beta-latest-ssl || echo firefox-latest-ssl)
    url="https://download.mozilla.org/?product=$product&lang=en-US&os="
    rm -rf "$ff" && mkdir -p "$ff"
    if [[ -n "$WINDOWS" ]]; then
      curl -fsSL --retry 3 -o "$ff.exe" "${url}win64"
      7z x -y -bso0 -bsp0 -o"$ff" "$ff.exe" && rm "$ff.exe"
      mv "$ff/core" "$ff/firefox"
    else
      curl -fsSL --retry 3 -o "$ff.tar.xz" "${url}linux64"
      tar -xf "$ff.tar.xz" -C "$ff" && rm "$ff.tar.xz"
    fi
    touch "$ff/firefox/application.ini"
  fi
  ini=$(tr -d '\r' < "$ff/firefox/application.ini")
  echo
  echo "== $channel: Firefox $(sed -n 's/^Version=//p' <<< "$ini"), build $(sed -n 's/^BuildID=//p' <<< "$ini")"
  "$PYTHON" -u "$HERE/run.py" --tweaks "$WORK/repo" --firefox "$ff/firefox" --themes "$WORK/themes" --compare "$WORK/reports" "$@" || status=1
done
exit $status
