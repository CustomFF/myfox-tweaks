# myfox-tweaks: the check

This branch holds only the check of the tweaks; the tweaks are on `master`.
It clones the repository, checks out `master` (or a release's commit) and
puts Firefox stable and beta, with those tweaks and MyFox's themes, through
the map of the window's states: on GitHub on Linux and on Windows, by hand
on the system it is run on.

```bash
git clone -b tests git@github.com:CustomFF/myfox-tweaks.git myfox-tweaks-tests
myfox-tweaks-tests/check.sh                     # this repository's master, stable and beta
myfox-tweaks-tests/check.sh --channel beta -- --only "tabs apart"
myfox-tweaks-tests/check.sh -- --update         # after checking: what applies now into covered.json
```

Or, beside a checkout of `master`: `git worktree add ../tweaks-tests tests`.
`check.sh` clones the repository that checkout belongs to, so it checks the
local `master`, commits not pushed yet included.

The release workflow on `master` (`tweaks.yml`) calls `check.yml` here
first, for the commit being released: a failed check is no release. Fix it,
move the tag, push it again. By hand: "Check the tweaks" in the Actions tab
(master's own `check.yml`, which calls the one here).

## The files

- `map.py`: the map. The states of the window the tweaks change (tabs
  horizontal or vertical, on either side, expanded or collapsed, apart from
  the sidebar; the launcher's row above the sidebar, and too narrow for its
  buttons; a tab under the pointer; split view, tab groups, pinned tabs; the
  extensions panel) and what has to be true in each: where things are and in
  what order, what is inside what, what is shown.
- `map.js`: puts the window into a step of a scenario and checks it, inside
  Firefox (through the debugger).
- `run.py`: starts Firefox (headless; on Windows in a window, for the
  system's frame and menus) on a new profile with the tweaks of
  `--tweaks DIR`, goes through the map, and with the tweaks' own
  `scripts/css-report.js` notes which of their CSS rules applied.
- `covered.json`: the rules some scenario reached, per system and channel. One of them
  no longer applying fails the run, as a failed check does.
- The reports: each release has the four of its check
  (`report-<system>-<channel>.json`: every rule, and the elements it hit).
  A run compares with the newest ones and lists the kinds of element a rule
  hits now and didn't there (in the log and the run's summary). It fails
  nothing: many are meant, and a Firefox update brings its own. The reports
  are GitHub's machines': run elsewhere, what Firefox shows by region differs.
- `check.sh`: the clone, the downloads (Firefox, the themes), run.py on each
  channel. `.github/workflows/check.yml` runs it.

A new state the tweaks style gets a scenario or a step in the map; a run
lists the rules no scenario reaches. A change on `master` meant to change
what applies (a selector rewritten, a rule removed) is followed here by
`check.sh -- --update`, which writes both channels of the system it runs on;
the others (or all of them) come from a run on GitHub, red as it is for the
lost rules:

```bash
gh run download <run> -D reports && ./run.py --update-from reports
```

A change to the check itself is tried on a `ci/` branch first (a push there
runs it): releases use this branch as it is.
