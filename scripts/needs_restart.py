#!/usr/bin/env python3
"""Whether a tweaks version, put over the previous one in a running Firefox,
needs a restart of it.

Usage:
    needs_restart.py PREVIOUS_TAG    prints "yes: <why>" or "no"

"no" only if all that changed in what is released (autoconfig/ and chrome/,
the previous tag against the files here) is read anew each time about:myfox
opens: the page's own files, and strings in the catalogs no module uses.
Anything else, or anything unclear (no such tag, no git), is "yes".

build-tweaks-dist.sh marks the newest version in changelog.json by it
("restart": false), and gives the page's links to its CSS and picture the
version: Firefox keeps those by URL while it runs.
"""
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = "autoconfig/myfox/about/"
# Not favicon.svg: a module uses it too (59-about-menu.js).
PAGE_FILES = {PAGE + n for n in ("about.html", "about.css", "about.js", "cat.svg")}
CATALOG_RE = re.compile(r"^autoconfig/myfox/i18n/[a-z-]+\.js$")
# A catalog's whole line: one key, one string.
ENTRY_RE = re.compile(r'^\s*"([\w.-]+)":\s*"(?:[^"\\]|\\.)*",?\s*$')


def git(*args):
    return subprocess.run(["git", "-c", "core.quotePath=false", "-C", ROOT, *args],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout


def module_keys():
    """The "aboutpage..." strings in the modules: keys, or the start of one
    put together there."""
    keys = set()
    for path in glob.glob(os.path.join(ROOT, "autoconfig", "myfox", "*.js")):
        with open(path, encoding="utf-8") as f:
            keys.update(re.findall(r"""["'`](aboutpage\b[\w.-]*)""", f.read()))
    return keys


def catalog_reason(tag, path, used):
    for line in git("diff", "--no-ext-diff", "--no-color", "-U0", tag, "--", path).splitlines():
        if line[:1] not in ("+", "-") or line.startswith(("+++ ", "--- ")):
            continue
        m = ENTRY_RE.match(line[1:])
        if not m:
            return f"{path}: {line[:60]!r} isn't one string"
        key = m.group(1)
        if not key.startswith("aboutpage."):
            return f"{path}: {key} isn't about:myfox's"
        if any(key.startswith(k) for k in used):
            return f"{path}: a module uses {key}"
    return None


def reason(previous):
    """Why a restart is needed, or None."""
    tag = f"refs/tags/{previous}"
    try:
        git("rev-parse", "--verify", "--quiet", tag + "^{commit}")
        added = git("ls-files", "--others", "--exclude-standard", "--", "autoconfig", "chrome").splitlines()
        if added:
            return f"{added[0]}: new"
        used = module_keys()
        changed = git("diff", "--no-ext-diff", "--no-renames", "--name-status", tag, "--", "autoconfig", "chrome")
        for line in changed.splitlines():
            status, path = line.split("\t")
            if status != "M":
                return f"{path}: added, removed or of another kind ({status})"
            if path in PAGE_FILES:
                continue
            if not CATALOG_RE.match(path):
                return path
            why = catalog_reason(tag, path, used)
            if why:
                return why
    except (OSError, subprocess.CalledProcessError, ValueError) as e:
        return f"can't compare with {previous}: {e}"
    return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    why = reason(sys.argv[1])
    print(f"yes: {why}" if why else "no")
