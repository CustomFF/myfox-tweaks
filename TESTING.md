# Testing these tweaks

An automated check of the map of the window's states (below), static
checks, and a manual checklist, run after applying the tweaks (by hand per `README.md`, or via
[myfox](https://github.com/CustomFF/myfox)) and restarting Firefox.
Test on beta first, stable only once beta looks right (Firefox's Nova
redesign is beta-only and several selectors depend on it).

## Static checks

```bash
for f in autoconfig/myfox.cfg autoconfig/myfox/*.js; do cp "$f" /tmp/fc.js && node --check /tmp/fc.js; done
grep -rn 'url(' chrome/user chrome/agent chrome/themed chrome/author | grep -v 'chrome://\|data:'   # relative url()s must use ../, nothing else
```

On a new Firefox version, before the checklist: `scripts/check-firefox.py`
(`--firefox DIR` for another install than MyFox's) reads the build's
`omni.ja` and lists the ids, classes, elements, attributes, properties, prefs
and `chrome://` files the tweaks name that the build no longer has. Names it
lacks on purpose go into `scripts/check-firefox.allow`.

master supports two Firefox versions, the current stable and the current beta;
an older Firefox takes an older release. So whatever neither has goes: run the
check on both (`--firefox <stable> --firefox <beta>`) and remove what it lists
as missing in every build. A workaround for a Firefox bug keeps its name in the
build after Mozilla fixes the bug, which the check can't see: its comment names
the version it is for ("Firefox 160 puts…"), and on a new beta grep the
comments for versions older than the stable and see if they are still needed.

What the CSS actually hits, in a running Firefox: `scripts/css-report.py`
(through `scripts/firefox_rdp_proxy.py`, or `--port` for a debugger server
of its own, a VM's through an ssh tunnel). Before saying a rule does or
doesn't touch something, ask it:

```bash
scripts/css-report.py --element '.titlebar-button'   # every rule of ours on those elements
scripts/css-report.py --open-views --save scan.json  # all pages and sidebar panels; per-file summary
scripts/css-report.py --load scan.json --rule user/30-toolbar-urlbar.css:13   # what one rule hits
scripts/css-report.py --load scan.json --broad 20    # rules hitting 20+ kinds of element
```

It is a snapshot: a rule for a state (hover, split view, tab groups,
vertical tabs) counts only if that state is on during the scan, and pages in
a content process (about:logins, about:newtab) aren't reached.

## The map: an automated check, run before every release

`tests/map.py` lists the states of the window the tweaks change (tabs
horizontal or vertical, on either side, expanded or collapsed, apart from
the sidebar; the launcher's row above the sidebar; a tab under the pointer)
and what has to be true in each: where things are and in what order, what
is inside what, what is shown. `tests/run.py` puts a new profile with this
checkout's tweaks and MyFox's themes through them, headless, and with
`scripts/css-report.js` notes which of our rules applied in some scenario:
a rule `tests/covered.json` has for the channel that no longer applies
fails the run, as a failed check does.

```bash
tests/run.py --firefox <a copy of Firefox> --themes <dir with myfox-dark.xpi, myfox-light.xpi>
tests/run.py --port 6100        # a test Firefox already running (never a profile in use)
tests/run.py --firefox … --themes … --update   # after checking: what applies now into covered.json
```

`.github/workflows/check.yml` runs it on Firefox stable and beta (by hand,
from the Actions tab), and the release workflow runs it first: a failed
check is no release. Fix it, move the tag, push it again.

A new state the tweaks style (a new rule, a new setting) gets a scenario or
a step in the map; the run lists the rules no scenario reaches. After a
change that is meant to change what applies, `--update` on both channels.

## Before a release: a new profile, stable and beta, Linux and Windows

What was checked on the beta has to keep working once that beta is the
stable, and a change for the next beta must not break it. A profile in
everyday use hides what a new one shows (Firefox keeps what was ever
switched on: the sidebar launcher's visibility, for one), so the release is
checked on a new profile MyFox makes (`myfox profile new`), not only on the
working one:

- [ ] on the current stable and the current beta, on Linux and on Windows
      (the VM): the checklist below on a new profile, with no settings
      touched first
- [ ] `scripts/css-report.py --open-views --save <os>-<channel>.json` on each
      (`linux-beta.json`, `windows-stable.json`, …), then
      `--load <os>-<channel>.json --diff <the previous release's>`: a rule that
      applied there and no longer does (or now hits something it didn't) is
      explained before the release, not after. The scans aren't kept in the
      repository: they go with the release
      (`gh release upload <tag> *.json`), and the previous ones come from
      there (`gh release download <previous tag> -p '*-*.json'`)
- [ ] anything found here holds the release

## Fresh profile, first start

- [ ] bookmarks toolbar has exactly two bookmarks ("Advanced settings" → about:config,
      "Add bookmarklets" → ddblm, `?lang=ru` for a Russian-language Firefox) with icons,
      and they survive a second restart
- [ ] no "Import bookmarks"/profile-avatar buttons; about:welcome doesn't show
- [ ] bookmarks toolbar always visible (`browser.toolbars.bookmarks.visibility=always`)
- [ ] compact density; AI/Pocket/sponsored content/telemetry off
- [ ] the chosen theme is active; "website appearance" follows it

## Styling

- [ ] floating "card" tabs with ears; page and sidebar are also cards; one
      consistent corner radius everywhere; no purple anywhere (new tab,
      about:preferences, buttons)
- [ ] sidebar: bookmarks/history/synced-tabs rows sit below the header, no
      pill shapes, tight; downloads panel has its own header/search/"Clear";
      passwords panel background matches the others
- [ ] round close (✕) buttons on tabs on hover, even with many tabs open;
      sidebar has its own close button
- [ ] about:preferences / about:logins / about:addons / about:processes use
      12px text, no pill-shaped rows
- [ ] light theme: the selected tab is set off with a shadow – check this on
      both stable and beta
- [ ] `userChrome.css`'s `@import user/*.css` picks up all files, and every
      `chrome/agent/*.css`, `chrome/themed/*.css` and `chrome/author/*.css` sheet registers – check
      **after a restart**:
      content-process pages (about:newtab, about:preferences) don't pick up
      a live agent-sheet re-registration, only a fresh start
- [ ] switching to a non-MyFox theme gives about:preferences and the sidebar
      Firefox's own buttons, toggles and checkboxes, and switching back
      brings ours back, without a restart

## Restart hook (`--myfox-restart`)

Run against a throwaway profile only: remoting finds the running instance
by profile path, so make sure no real Firefox shares it.

- [ ] Firefox running with a few tabs, `firefox --myfox-restart` (same
      install, same profile): the main process exits, a new one starts, the
      tabs come back, and no extra window or tab opens
- [ ] Firefox not running, `firefox --myfox-restart`: a normal start, no
      second restart, no "unrecognized command line flag" in the Browser
      Console
- [ ] a URL, `--new-window <url>`, `--private-window` sent to a running
      Firefox still open as before

## A foreign profile stays untouched

Create a second profile in the same Firefox install, without applying any
tweaks to it, and launch `firefox -P <name>`:

- [ ] no files under `<profile>/chrome/`, no `.myfox` marker, no `myfox.*`
      prefs set, no bookmarks added – plain stock Firefox

## Bookmarklets (ddblm)

```bash
MYFOX_DDBLM_LOCAL=/path/to/ddblm-checkout <however you apply tweaks>   # to test local ddblm edits
```

- [ ] `<profile>/chrome/` has `blm_panel.css` and every `panel-icons/*.svg`
      (including `import-bookmarklets.svg`)
- [ ] icons and hidden labels apply; drag-and-drop from the gallery works
- [ ] an unreachable source (404) is a warning + skip, never a hard failure

## Applying by hand (README.md's own instructions)

- [ ] on a throwaway profile, follow `README.md`'s steps 1-4 exactly – the
      tweaks work
- [ ] skip the `.myfox` marker in step 3 – the tweaks do **not** apply; no
      error, just silently inert (by design – see `autoconfig/myfox.cfg`'s
      guard)

## After editing styles/scripts

- [ ] `myfox.cfg`: `node --check` passes; a real Firefox start (not
      `--headless --screenshot` – it exits before the async setup runs)
      applies the same `myfox.*` prefs and bookmarks as before, no errors in
      the Browser Console
- [ ] after splitting/moving CSS, diff computed styles before/after on a
      live Firefox (main window + sidebars) – should be identical
- [ ] `scripts/reload_userchrome.py` (talks to `scripts/firefox_rdp_proxy.py`
      for hot-reload) still works: `userChrome.css` + `agent/*.css` reload
      without a restart

## Where to look

- profile: `about:support` → "Profile Folder"
- Browser Console: `about:devtools-toolbox` or Ctrl+Shift+J, for `myfox.cfg`/JS errors
- a local ddblm checkout for `MYFOX_DDBLM_LOCAL`: wherever you cloned
  [ddblm](https://github.com/CustomFF/ddblm)
